"""ใช้งานแบบ command line (M1)
  python cli.py index <โฟลเดอร์ข้อมูล>
  python cli.py ask <โฟลเดอร์ข้อมูล> "คำถาม"
"""
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
from engine import Engine

def main():
    if len(sys.argv) < 3:
        print(__doc__); return
    cmd, data = sys.argv[1], sys.argv[2]
    db = os.environ.get("FC_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.db")
    eng = Engine(data, db)
    t = time.time(); st = eng.index(log=print if cmd == "index" else (lambda *_: None))
    if cmd == "index":
        print(f"\nเสร็จใน {time.time()-t:.2f} วินาที: {st}")
    elif cmd == "ask":
        q = " ".join(sys.argv[3:])
        t = time.time(); res = eng.search(q)
        print(f"คำถาม: {q}   ({(time.time()-t)*1000:.0f} ms)\n")
        if not res:
            print("ไม่พบข้อมูล")
        for i, r in enumerate(res, 1):
            print(f"{i}. [{Engine.source(r)}]  (คะแนน {r['score']}, ตรง {int(r['coverage']*100)}%)")
            print(f"   {r['text'][:200]}\n")

if __name__ == "__main__":
    main()
