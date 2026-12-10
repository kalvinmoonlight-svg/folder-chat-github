"""ค้นหา → (ถ้าจำเป็น) ให้ AI เรียบเรียงคำตอบพร้อมอ้างอิง → ตรวจคำตอบด้วยโค้ด
หลัก: ตัวเลข/วันที่/สถานะ ให้โค้ดคำนวณ  AI แค่เรียบเรียง  ถ้าไม่แน่ใจ → ไม่พบ
"""
import datetime as dt, re
from engine import Engine
from dates import find_dates, question_date, thai_long

NOT_FOUND = "ไม่พบข้อมูลในไฟล์"

# คำถามที่ต้องนับ/รวม/คำนวณ → เวอร์ชันนี้ยังไม่ทำ (กัน AI เดาตัวเลข)
CALC = re.compile(
    r"กี่รายการ|ทั้งหมดกี่|รวมทั้งหมด|รวมเป็น(เงิน)?|รวมกี่|ยอดรวม|ผลรวม|เฉลี่ย|"
    r"ประหยัด(ได้)?(กี่|เท่า)|ส่วนต่าง|ต่างกัน(กี่|เท่า)|ถูกกว่า(กี่|เท่า)|แพงกว่า(กี่|เท่า)|ลดไป(กี่|เท่า)|"
    r"มีกี่(สาขา|แบบ|ชนิด|ประเภท|ไฟล์|แถว|คน|งาน|โปร)|"
    r"\bhow many\b|\btotal\b|\bsum\b|\baverage\b", re.I)
CALC_MSG = ("คำถามนี้ต้องนับหรือคำนวณตัวเลข ซึ่งเวอร์ชันนี้ยังทำไม่ได้ "
            "(ตั้งใจไม่ให้ AI เดาตัวเลขเอง เพื่อกันข้อมูลผิด) ด้านล่างคือข้อมูลที่เกี่ยวข้อง ตรวจจากไฟล์ได้เลยครับ")

# คำถามที่ต้องเห็น "ทุกแถว" ถึงจะตอบได้ครบ/ถูก (ลิสต์ หรือ มากที่สุด/น้อยที่สุด)
LISTY = re.compile(
    r"(ใคร|อะไร|ไหน|อัน|รุ่น|ที่)บ้าง|รายชื่อ|ทุก(รายการ|คน|อัน|สาขา|ตัว|รุ่น|ชิ้น)|ทั้งหมด|"
    r"(ถูก|แพง|มาก|น้อย|สูง|ต่ำ|ใหม่|เก่า|เร็ว|ช้า|ใหญ่|เล็ก)ที่สุด|สูงสุด|ต่ำสุด|ล่าสุด|อันดับ|"
    r"\blist\b|\ball\b|cheapest|most expensive", re.I)


GREET = re.compile(r"^\s*(สวัสดี|หวัดดี|ดีครับ|ดีค่ะ|hello|hi\b|hey\b)", re.I)
THANKS = re.compile(r"^\s*(ขอบคุณ|ขอบใจ|thank)", re.I)
HELP = re.compile(r"(ทำอะไรได้(บ้าง)?|ใช้(งาน)?(ยังไง|อย่างไร)|ช่วยอะไรได้|^\s*help\s*$|วิธีใช้)", re.I)


def chat_reply(q, eng):
    """คำทักทาย/ขอบคุณ/ถามวิธีใช้ → ตอบด้วยข้อความเตรียมไว้ (ไม่เรียก AI)"""
    if len(q) > 40:
        return None
    if THANKS.search(q):
        return "ยินดีครับ 🙂 มีอะไรให้ค้นจากไฟล์อีก ถามได้เลย"
    if GREET.search(q) or HELP.search(q):
        files = eng.file_list()
        if files:
            names = ", ".join(files[:3]) + (f" และอีก {len(files) - 3} ไฟล์" if len(files) > 3 else "")
            have = f"ตอนนี้มี {len(files)} ไฟล์ ({names})"
        else:
            have = "ตอนนี้ยังไม่มีไฟล์ — คัดลอกไฟล์ Excel / CSV / TXT ใส่โฟลเดอร์ my_data แล้วกด \"อ่านไฟล์ใหม่\""
        return (f"สวัสดีครับ 👋 ผมช่วยค้นข้อมูลจากไฟล์ในโฟลเดอร์ของคุณได้ {have}\n"
                "ลองถามเช่น \"สินค้ารหัส ... ราคาเท่าไหร่\" หรือ \"ลูกค้าชื่อ ... เบอร์อะไร\" "
                "ทุกคำตอบจะบอกว่ามาจากไฟล์ไหน แถวไหน")
    return None


def system_prompt(today):
    return f"""คุณคือผู้ช่วยค้นหาข้อมูลจากไฟล์ของผู้ใช้
วันนี้คือ{thai_long(today)}
กฎที่ต้องทำตามเคร่งครัด:
1. ตอบจาก "ข้อมูลอ้างอิง" ที่ให้มาเท่านั้น ห้ามใช้ความรู้อื่น ห้ามเดา
2. ใส่เลขอ้างอิงท้ายประโยค เช่น [1] หรือ [2][3]
3. ถ้าข้อมูลอ้างอิงไม่มีคำตอบของคำถามนี้ตรงๆ ให้ตอบเพียงว่า "{NOT_FOUND}" ห้ามเอาข้อมูลของคนอื่นหรือสินค้าอื่นที่ชื่อคล้ายกันมาตอบแทน
4. คัดลอกตัวเลข ชื่อ รหัส ให้ตรงตามข้อมูลอ้างอิง เขียนวันที่ตามรูปแบบในข้อมูล (เช่น 2026-12-19) ห้ามแปลงเป็น พ.ศ.
5. ถ้าข้อมูลเป็นช่วงวันที่ ต้องบอกทั้งวันเริ่มและวันสิ้นสุด
6. ข้อความ [ระบบคำนวณ: ...] โปรแกรมคำนวณไว้แล้วและถูกต้อง ให้ใช้ตอบเรื่องวันที่และสถานะ (ยังใช้ได้/หมดแล้ว/ยังไม่เริ่ม) ห้ามคำนวณวันที่เอง
7. ถ้าคงเหลือหรือจำนวนเป็น 0 แปลว่าสินค้าหมด ให้ตอบว่าหมด
8. ถ้ามีหลายรายการที่ตรงกับคำถาม ให้ตอบครบทุกรายการ
9. ห้ามบวก ลบ คูณ หาร หรือนับจำนวนเอง
   - ถ้าผู้ใช้ถามถึงผลรวม/เฉลี่ย/มากสุด/น้อยสุด/ทั้งหมด → ตอบเพียง: "ต้องนับหรือคำนวณตัวเลข ซึ่งเวอร์ชันนี้ยังทำไม่ได้"
   - ยกเว้น: ถ้าข้อมูลอ้างอิงมีตัวเลขที่ผู้ใช้ถามอยู่แล้ว (เช่น "SRP เท่าไหร่" → ดึงค่า SRP จากตาราง) ให้ตอบตามข้อมูลนั้น
   - **ข้อยกเว้น:** ถ้าคำถามเป็น "มีราคาเท่าไหร่" หรือ "ราคาสินค้าอะไรบ้าง" → ให้ดึงรายการราคาออกมาเป็นตาราง ไม่ใช่ปฏิเสธ
   - ห้ามเดาตัวเลขที่ไม่มีในข้อมูลอ้างอิง
10. ตอบภาษาไทย สั้น กระชับ
11. **สำคัญมาก**: ถ้าข้อมูล Coming from Excel/CSV ที่มีคอลัมน์ชัดเจน (เช่น Product Name, Price, SRP) ให้ตอบเป็น **markdown table** เท่านั้น ห้ามตอบเป็นข้อความยาวๆ ตัวอย่าง:

| Product Name | Dealer Ex.Vat | Dealer In.Vat | SRP |
|--------------|---------------|---------------|-----|
| CPU INTEL CORE i5 - 14400F | 32995 | 35304.65 | 40449 |

12. ถ้ามีหลายแถวให้ใส่ทุกแถวในตารางเดียวกัน อย่าแยกเป็นหลายย่อหน้า"""


def annotate(r, today, qdate):
    """โค้ดคำนวณสถานะวันที่ของแถว แล้วแปะให้ AI อ่าน (AI ไม่ต้องเทียบวันที่เอง)"""
    ds = find_dates(r["text"])
    if not ds:
        return ""
    s, e = min(ds), max(ds)
    notes = []
    if s == e:
        notes.append("ณ วันนี้ " + ("ผ่านมาแล้ว" if e < today else "คือวันนี้" if e == today else "ยังไม่ถึง"))
    else:
        notes.append("ณ วันนี้ " + ("สิ้นสุดแล้ว ใช้ไม่ได้แล้ว" if e < today else
                                   "ยังไม่เริ่ม" if s > today else "อยู่ในช่วง ใช้ได้อยู่"))
    if qdate:
        inside = s <= qdate <= e
        notes.append(f"วันที่ที่ถาม {qdate.isoformat()} {'อยู่ในช่วงนี้' if inside else 'ไม่อยู่ในช่วงนี้'}")
    return "[ระบบคำนวณ: " + " | ".join(notes) + "]"


def source_blocks(results, eng, today, qdate):
    blocks = []
    for r in results:
        body = eng.neighbors(r)
        note = annotate(r, today, qdate)
        ctx = f"(หัวข้อ: {r['context']})\n" if r["context"] else ""
        blocks.append(f"{ctx}{body}" + (f"\n{note}" if note else ""))
    return blocks


def build_prompt(question, results, eng, today, qdate=None):
    blocks = source_blocks(results, eng, today, qdate)
    body = "\n\n".join(f"[{i}] ที่มา: {Engine.source(r)}\n{b}" for i, (r, b) in enumerate(zip(results, blocks), 1))
    user = "ข้อมูลอ้างอิง:\n\n" + body + f"\n\nคำถาม: {question}"
    return [{"role": "system", "content": system_prompt(today)}, {"role": "user", "content": user}], blocks


# AI ตอบ "ไม่พบ" ได้หลายแบบ เช่น "ไม่มีข้อมูล RTX 5090 ในไฟล์", "ไม่มีลูกค้าที่จังหวัดเชียงราย"
# แต่ต้องไม่จับ "ไม่มีของ (หมด)" ซึ่งเป็นคำตอบจริง
NF = re.compile(r"ไม่พบข้อมูล|ไม่มีข้อมูล|ไม่พบ.{0,40}ในไฟล์|ไม่มี.{0,40}ในไฟล์|^\s*ไม่มี(ลูกค้า|สาขา|รายการ|สินค้า|พนักงาน)ที่")


def is_not_found(answer):
    return len(answer) < 160 and NF.search(answer) is not None


NUM = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?(?![A-Za-z0-9])")  # ไม่นับเลขที่ติดตัวอักษร เช่น DDR5, Gen4, 16x2


def _nums(s):
    s = re.sub(r"\[\d+\]", " ", s)               # ตัดเลขอ้างอิง [1]
    s = re.sub(r"(?<=\d),(?=\d{3})", "", s)      # 1,500 → 1500
    return NUM.findall(s)


def verify(answer, results, blocks, today):
    """ตรวจด้วยโค้ด: อ้างอิงต้องมีจริง และตัวเลขทุกตัวต้องอยู่ในแหล่งที่ให้ไป (พ.ศ./ค.ศ. ถือเป็นปีเดียวกัน)"""
    flags = []
    if is_not_found(answer):
        return {"not_found": True, "cited": [], "flags": flags}
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})
    bad = [n for n in cited if not 1 <= n <= len(results)]
    if not cited:
        flags.append("ไม่มีเลขอ้างอิง")
    if bad:
        flags.append(f"อ้างอิงที่ไม่มีจริง {bad}")
    src = " ".join(blocks + [r["context"] for r in results] + [today.isoformat(), str(today.day)])
    have = set(_nums(src))
    unknown = []
    for n in _nums(answer):
        if n in have:
            continue
        if len(n) == 4 and n.isdigit() and (str(int(n) - 543) in have or str(int(n) + 543) in have):
            continue  # 2569 ↔ 2026
        unknown.append(n)
    if unknown:
        flags.append(f"ตัวเลขที่ไม่พบในแหล่ง {unknown}")
    return {"not_found": False, "cited": [n for n in cited if n not in bad], "flags": flags}


def retrieve(eng, question, today, k=5):
    qdate = question_date(question, today)
    if LISTY.search(question):
        k = max(k, 8)   # คำถามแบบลิสต์ ให้ AI เห็นมากขึ้นหน่อย
    results = eng.search(question, k=k)
    if qdate:  # คำถามมีวันที่ → เอาแถวที่ช่วงวันที่ครอบวันนั้นขึ้นก่อน
        hits = eng.date_hits(qdate, limit=6)
        seen, merged = set(), []
        for r in hits + results:
            if r["id"] not in seen:
                seen.add(r["id"]); merged.append(r)
        results = merged[:8]
    return results, qdate


def ask(eng, llm, question, k=5, today=None):
    today = today or dt.date.today()
    base = {"results": [], "cited": [], "flags": [], "stats": {}, "not_found": False}
    reply = chat_reply(question, eng)
    if reply:
        return {**base, "answer": reply, "kind": "chat"}
    results, qdate = retrieve(eng, question, today, k)
    if not results:   # ค้นไม่เจออะไรเลย → ไม่ต้องเรียก AI
        return {**base, "answer": NOT_FOUND, "not_found": True, "kind": "not_found"}
    if CALC.search(question):
        return {**base, "answer": CALC_MSG, "results": results, "kind": "calc",
                "cited": list(range(1, len(results) + 1))}
    note = None
    if LISTY.search(question):  # ลิสต์/มากที่สุด: เช็คว่าในไฟล์มีแถวที่ตรงมากกว่าที่ AI ได้อ่านไหม
        best, n_best = eng.match_stats(question)
        if n_best > len(results):   # เตือนเฉพาะเมื่อในไฟล์มีรายการที่ตรงมากกว่าที่ AI ได้อ่านจริง (เช่น 8 จาก 20)
            more = "มากกว่า 5,000" if n_best >= 5000 else f"{n_best:,}"
            note = (f"คำตอบนี้มาจาก {len(results)} รายการที่ค้นเจอก่อน จากที่ตรงกับคำถามทั้งหมด {more} รายการ "
                    "— อาจไม่ครบ หรือไม่ใช่ค่ามากที่สุด/น้อยที่สุดจริง ตรวจในไฟล์ได้")
    messages, blocks = build_prompt(question, results, eng, today, qdate)
    text, stats = llm.chat(messages)
    v = verify(text, results, blocks, today)
    if v["not_found"]:  # ใช้ข้อความมาตรฐานเดียวกันเสมอ และไม่แสดงเลขอ้างอิงที่ชวนเข้าใจผิด
        return {**base, "answer": NOT_FOUND, "raw_answer": text, "results": results, "stats": stats,
                "kind": "not_found", **v}
    return {**base, "answer": text, "results": results, "stats": stats, "kind": "answer", "note": note, **v}
