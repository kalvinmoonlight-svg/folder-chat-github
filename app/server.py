"""หน้าแชทแบบเว็บในเครื่อง (เปิดเฉพาะ 127.0.0.1 คนอื่นในเครือข่ายเข้าไม่ได้)
  python app/server.py [--data โฟลเดอร์] [--llm http://127.0.0.1:8081] [--model ชื่อ]
- อ่านไฟล์เบื้องหลัง (หน้าเว็บเปิดได้ทันที มีแถบความคืบหน้า)
- ปิดหน้าเว็บ → โปรแกรมปิดตัวเอง (คืน VRAM)
- logs/log.txt = ข้อมูลเทคนิคสำหรับผู้พัฒนา (ไม่มีชื่อไฟล์/คำถาม/เนื้อหา)
- logs/chat_history.md = คำถาม-คำตอบ (ส่วนตัว)
"""
import argparse, datetime, json, os, sys, threading, time, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from engine import Engine, MAX_FILES, MAX_ROWS
from llm import LLM
import answer

ap = argparse.ArgumentParser()
ap.add_argument("--data", default=os.path.join(ROOT, "ใส่ไฟล์ตรงนี้"))
ap.add_argument("--llm", default="http://127.0.0.1:8081")
ap.add_argument("--model", default="")
ap.add_argument("--port", type=int, default=7860)
ap.add_argument("--db", default=os.path.join(ROOT, "runtime", "index.db"))
ap.add_argument("--logs", default=os.path.join(ROOT, "logs"))
ap.add_argument("--idle", type=int, default=120, help="วินาทีที่ไม่มีหน้าเว็บเปิด แล้วให้ปิดโปรแกรม (0 = ไม่ปิด)")
ap.add_argument("--no-browser", action="store_true")
a = ap.parse_args()

os.makedirs(a.data, exist_ok=True); os.makedirs(os.path.dirname(a.db), exist_ok=True); os.makedirs(a.logs, exist_ok=True)
DATA = os.path.realpath(a.data)
eng, llm = Engine(DATA, a.db), LLM(a.llm)
qlock, ilock = threading.Lock(), threading.Lock()   # qlock = ใช้ฐานข้อมูล, ilock = กันอ่านไฟล์ซ้อน
LOG = os.path.join(a.logs, "log.txt")
HIST = os.path.join(a.logs, "chat_history.md")
STATIC = os.path.join(HERE, "static", "index.html")
state = {"indexing": False, "progress": None, "last_index": None, "files": []}
alive = {"last": None}
srv = None


def log(msg):
    """log เทคนิค — ห้ามใส่ชื่อไฟล์ คำถาม หรือเนื้อหาข้อมูลผู้ใช้"""
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 1_000_000:
            os.replace(LOG, os.path.join(a.logs, "log.old.txt"))
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} [app] {msg}\n")
    except OSError:
        pass


def safe_trace():
    return traceback.format_exc().replace(DATA, "<data>").replace(ROOT, "<app>")[-1500:]


def load_files():
    rows = eng.db.execute("SELECT path, chunks, error, note FROM files ORDER BY path").fetchall()
    return [{"path": p, "chunks": c, "error": e, "note": n} for p, c, e, n in rows]


def do_index():
    if not ilock.acquire(blocking=False):
        return  # กำลังอ่านอยู่แล้ว
    try:
        state["indexing"] = True; state["progress"] = {"done": 0, "total": 0, "rows": 0}; t = time.time()
        def prog(done, total, rel, rows):
            state["progress"] = {"done": done, "total": total, "rows": rows}
        with qlock:
            try:
                st = eng.index(log=lambda *_: None, progress=prog)
            except Exception:
                st = {"crash": True}; log("index crashed:\n" + safe_trace())
            state["files"] = load_files()
        st["seconds"] = round(time.time() - t, 2)
        state["last_index"] = st
        log(f"index: {st} | limits {MAX_FILES} files / {MAX_ROWS} rows")
    finally:
        state["indexing"] = False
        ilock.release()


def start_index():
    threading.Thread(target=do_index, daemon=True).start()


def write_history(q, res):
    try:
        new = not os.path.exists(HIST)
        with open(HIST, "a", encoding="utf-8") as f:
            if new:
                f.write("# ประวัติคำถาม-คำตอบ (ข้อมูลส่วนตัว อยู่ในเครื่องนี้เท่านั้น)\n\n")
            f.write(f"## {datetime.datetime.now():%Y-%m-%d %H:%M:%S} — {q}\n\n**คำตอบ:** {res['answer']}\n\n")
            if res["flags"]:
                f.write(f"**⚠️ ระบบตรวจพบ:** {', '.join(res['flags'])}\n\n")
            for i, r in enumerate(res["results"], 1):
                f.write(f"- [{i}] {Engine.source(r)}{'  ← อ้างอิง' if i in res['cited'] else ''}\n")
            f.write("\n---\n\n")
    except OSError:
        pass


def watchdog():
    """ไม่มีหน้าเว็บส่งสัญญาณมานานเกิน --idle วินาที → ปิดโปรแกรม (llama-server จะถูกปิดตามโดย 2-เปิดใช้งาน.bat)"""
    while True:
        time.sleep(5)
        last = alive["last"]
        if a.idle and last is not None and time.time() - last > a.idle:
            print("Chat page closed -> stopping program to free GPU memory.")
            log(f"no page heartbeat for {a.idle}s -> shutdown")
            srv.shutdown(); return


class H(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):  # กันเว็บอื่นแอบเรียก API ผ่าน DNS rebinding
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def _status(self):
        return {"model": a.model, "data_dir": DATA, "indexing": state["indexing"], "progress": state["progress"],
                "last_index": state["last_index"], "files": state["files"],
                "limits": {"files": MAX_FILES, "rows": MAX_ROWS}}

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            return self._send(200, open(STATIC, "rb").read(), "text/html; charset=utf-8")
        if p == "/api/status":
            return self._send(200, self._status())
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            body = {}
        if p == "/api/ping":
            alive["last"] = time.time()
            return self._send(200, {"ok": True})
        if p == "/api/bye":  # หน้าเว็บกำลังปิด → ปิดโปรแกรมใน ~15 วินาที ถ้าไม่มีหน้าอื่นส่งสัญญาณมา
            if a.idle:
                alive["last"] = time.time() - a.idle + 15
            return self._send(200, {"ok": True})
        if p == "/api/ask":
            alive["last"] = time.time()
            q = (body.get("q") or "").strip()[:500]
            if not q:
                return self._send(400, {"error": "กรุณาพิมพ์คำถาม"})
            if state["indexing"]:
                pr = state["progress"] or {}
                return self._send(409, {"error": f"กำลังอ่านไฟล์อยู่ ({pr.get('done', 0)}/{pr.get('total', '?')}) รอสักครู่แล้วถามใหม่"})
            t = time.time()
            try:
                with qlock:
                    res = answer.ask(eng, llm, q)
            except Exception as e:
                log(f"ask failed: {type(e).__name__}\n{safe_trace()}")
                return self._send(503, {"error": f"เชื่อมต่อ AI ไม่ได้ ({type(e).__name__}) ลองปิดแล้วเปิด 2-เปิดใช้งาน.bat ใหม่"})
            log(f"ask: kind={res.get('kind')} {time.time() - t:.2f}s sources={len(res['results'])} flags={len(res['flags'])} partial={bool(res.get('note'))}")
            write_history(q, res)
            src = []
            with qlock:
                for i, r in enumerate(res["results"], 1):
                    before, after = eng.context_lines(r)
                    src.append({"n": i, "label": Engine.source(r), "path": r["path"], "text": r["text"],
                                "before": before, "after": after, "context": r["context"], "cited": i in res["cited"]})
            return self._send(200, {"answer": res["answer"], "not_found": res["not_found"], "kind": res.get("kind", "answer"),
                                    "flags": res["flags"], "note": res.get("note"), "sources": src, "stats": res.get("stats", {})})
        if p == "/api/reindex":
            start_index()
            time.sleep(0.2)
            return self._send(200, self._status())
        if p == "/api/open":  # เปิดไฟล์ด้วยโปรแกรมของ Windows (เฉพาะไฟล์ในโฟลเดอร์ข้อมูล)
            full = os.path.realpath(os.path.join(DATA, body.get("path", "")))
            if not full.startswith(DATA + os.sep) or not os.path.isfile(full):
                return self._send(400, {"error": "ไม่พบไฟล์"})
            if not hasattr(os, "startfile"):
                return self._send(501, {"error": "เปิดไฟล์ได้เฉพาะบน Windows"})
            os.startfile(full)
            return self._send(200, {"ok": True})
        if p == "/api/open_folder":
            if hasattr(os, "startfile"):
                os.startfile(DATA)
                return self._send(200, {"ok": True})
            return self._send(501, {"error": "เปิดโฟลเดอร์ได้เฉพาะบน Windows"})
        self._send(404, {"error": "not found"})


if __name__ == "__main__":
    url = f"http://127.0.0.1:{a.port}/"
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    except OSError:
        print(f"ERROR: port {a.port} is busy (chat already open?). Close the other window and try again.")
        log(f"port {a.port} busy"); sys.exit(2)
    with qlock:
        state["files"] = load_files()
    log(f"server start model={a.model} python={sys.version.split()[0]}")
    start_index()
    threading.Thread(target=watchdog, daemon=True).start()
    print(f"Chat page: {url}")
    print("Close the chat page (or this window) to stop the program.")
    if not a.no_browser:
        threading.Timer(1.0, webbrowser.open, args=[url]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    log("server stop")
