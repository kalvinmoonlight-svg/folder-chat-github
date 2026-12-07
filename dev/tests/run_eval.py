"""วัดผลการค้นหา: hit@1 / hit@5 แยกตามประเภทคำถาม"""
import json, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "app"))
from engine import Engine

db = os.environ.get("FC_DB") or os.path.join(tempfile.gettempdir(), "fc_eval.db")
eng = Engine(os.path.join(HERE, "..", "test_data"), db)
eng.index(log=lambda *_: None)
qs = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
by, fails, times = {}, [], []
for x in qs:
    t = time.time(); res = eng.search(x["q"], k=5); times.append(time.time() - t)
    ok = [r["path"].endswith(x["file"]) and x["has"] in (r["text"] + r["sheet"]) for r in res]
    rank = ok.index(True) + 1 if True in ok else None
    b = by.setdefault(x["type"], [0, 0, 0]); b[0] += 1; b[1] += rank == 1; b[2] += rank is not None
    if rank != 1:
        top = Engine.source(res[0]) if res else "-"
        fails.append(f"  {'✗' if rank is None else f'อันดับ {rank}'}  {x['q']}   (อันดับ 1 ได้: {top})")
tot = [sum(v[i] for v in by.values()) for i in range(3)]
print(f"{'ประเภท':<10}{'จำนวน':>6}{'hit@1':>8}{'hit@5':>8}")
for k, (n, h1, h5) in list(by.items()) + [("รวม", tot)]:
    print(f"{k:<10}{n:>6}{h1:>8}{h5:>8}")
print(f"\nเวลาค้นหาเฉลี่ย {sum(times)/len(times)*1000:.0f} ms/คำถาม")
print("\nข้อที่ไม่ได้อันดับ 1:"); print("\n".join(fails) or "  -")
