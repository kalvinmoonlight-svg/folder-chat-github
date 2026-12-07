"""วัดผล AI ตอบจากไฟล์ → เขียนผลลง results/
  python tests/run_eval_m2.py --model ชื่อ [--suite m2|shop] [--url ...] [--mock]
  ชุด m2   = test_data       + questions_m2.json
  ชุด shop = test_data_shop  + questions_shop.json   (วันนี้ถูกล็อกเป็น 2026-12-04 ให้ผลคงที่)
"""
import argparse, datetime as dt, json, os, re, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "..", "app"))   # ROOT = dev/
from engine import Engine
from llm import LLM
import answer

SUITES = {"m2": ("test_data", "questions_m2.json"), "shop": ("test_data_shop", "questions_shop.json"),
          "list": ("test_data_list", "questions_list.json"), "docs": ("test_data_docs", "questions_docs.json")}
ap = argparse.ArgumentParser()
ap.add_argument("--model", default="unknown"); ap.add_argument("--url", default="http://127.0.0.1:8081")
ap.add_argument("--suite", default="m2", choices=SUITES); ap.add_argument("--today", default="2026-12-04")
ap.add_argument("--mock", action="store_true", help="ไม่เรียก AI จริง ใช้ทดสอบ pipeline")
a = ap.parse_args()
TODAY = dt.date.fromisoformat(a.today)

class Mock:
    def chat(self, messages, **kw): return answer.NOT_FOUND, {"seconds": 0}

data_dir, qfile = SUITES[a.suite]
db = os.path.join(tempfile.gettempdir(), f"fc_eval_{a.suite}.db")
eng = Engine(os.path.join(ROOT, data_dir), db); eng.index(log=lambda *_: None)
llm = Mock() if a.mock else LLM(a.url)
served = "mock"
if not a.mock:
    import urllib.request
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        served = ",".join(m.get("id", "?") for m in json.loads(op.open(a.url.rstrip("/") + "/v1/models", timeout=5).read()).get("data", []))
    except Exception as e:
        served = f"unknown ({type(e).__name__})"
print(f"model answering at {a.url}: {served}")
qs = json.load(open(os.path.join(HERE, qfile), encoding="utf-8"))

def judge(x, r):
    expect = x.get("expect") or ("answer" if (x.get("re") or x.get("re_all") or "note" in x) else "not_found")
    kind = r.get("kind", "answer")
    if expect != "answer":
        ok = kind == expect
        return ok, ("✅ " + {"not_found": "ตอบไม่พบ ถูกต้อง", "calc": "แจ้งว่าคำนวณไม่ได้ ถูกต้อง", "chat": "ตอบทักทาย ถูกต้อง"}[expect]) if ok \
            else ("🚨 แต่งคำตอบ (ควรตอบไม่พบ)" if expect == "not_found" else f"❌ ควรเป็น {expect} แต่ได้ {kind}")
    if kind == "not_found":
        return False, "❌ ตอบไม่พบ ทั้งที่มีคำตอบ"
    pats = x.get("re_all") or ([x["re"]] if x.get("re") else [])
    ok = all(re.search(p, r["answer"]) for p in pats) and not (x.get("not_re") and re.search(x["not_re"], r["answer"]))
    if "note" in x and bool(r.get("note")) != x["note"]:
        return False, "❌ ควรมีคำเตือนว่าไม่ครบ แต่ไม่มี" if x["note"] else "❌ เตือนว่าไม่ครบ ทั้งที่ครบแล้ว"
    return ok, "✅ ถูก" if ok else "❌ ตอบผิด/ไม่ครบ"

rows, by = [], {}
for x in qs:
    t = time.time()
    try:
        r = answer.ask(eng, llm, x["q"], today=TODAY); err = None
    except Exception as e:
        r, err = {"answer": "", "kind": "error", "flags": [], "stats": {}}, f"{type(e).__name__}: {e}"
    ok, verdict = judge(x, r)
    if err: verdict, ok = f"💥 error {err}", False
    b = by.setdefault(x["type"], [0, 0]); b[0] += 1; b[1] += ok
    rows.append({"q": x["q"], "type": x["type"], "ok": ok, "verdict": verdict, "kind": r.get("kind"), "answer": r["answer"], "note": r.get("note"),
                 "flags": r["flags"], "stats": r.get("stats", {}), "wall_s": round(time.time() - t, 2),
                 "sources": [Engine.source(s) for s in r.get("results", [])]})
    print(f"{verdict:<34} {x['q']}  ->  {r['answer'][:90]!r}")

total = sum(v[1] for v in by.values()), len(qs)
st = [r["stats"] for r in rows if r["stats"].get("seconds")]
avg = lambda k: round(sum(s[k] for s in st if s.get(k)) / max(1, sum(1 for s in st if s.get(k))), 1)
flagged = [r for r in rows if r["flags"]]
os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{a.suite}_{a.model}")
md = [f"# ผล ชุด {a.suite} — {a.model}  (วันนี้ = {TODAY})", "", f"- ถูก **{total[0]}/{total[1]}** ข้อ", f"- โมเดลที่ตอบจริง (จาก server): `{served}`",
      f"- คำตอบที่ระบบตรวจเจอจุดน่าสงสัย (flag): {len(flagged)} ข้อ",
      f"- เวลาตอบเฉลี่ย {avg('seconds')} วินาที | สร้างคำตอบ {avg('gen_tok_per_s')} token/s", "",
      "| ประเภท | ถูก |", "|---|---|"] + [f"| {k} | {v[1]}/{v[0]} |" for k, v in by.items()] + ["", "## รายข้อ", ""]
for r in rows:
    md += [f"### {r['verdict']} — {r['q']}", f"คำตอบ: {r['answer']}", f"คำเตือน: {r['note'] or '-'}", f"flag: {r['flags'] or '-'} | {r['stats']}",
           "ที่มาที่ค้นเจอ: " + "; ".join(r["sources"][:8]), ""]
open(os.path.join(ROOT, "results", f"{safe}.md"), "w", encoding="utf-8").write("\n".join(md))
json.dump(rows, open(os.path.join(ROOT, "results", f"{safe}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\nรวม: ถูก {total[0]}/{total[1]}  -> results/{safe}.md")
