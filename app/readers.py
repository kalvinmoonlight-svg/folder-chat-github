"""อ่านไฟล์ Excel / CSV / TXT แล้วแตกเป็นชิ้น (chunk) พร้อมที่มา"""
import csv, datetime, io, os, sys
from dataclasses import dataclass

SUPPORTED = {".xlsx", ".xlsm", ".csv", ".txt", ".md", ".docx", ".pdf"}
# ไฟล์ที่คนมักใส่มา แต่ยังไม่รองรับ → แจ้งผู้ใช้แทนการเงียบหาย
UNSUPPORTED = {
    ".xls": "Excel แบบเก่า (.xls) ยังไม่รองรับ — เปิดแล้ว Save As เป็น .xlsx", ".xlsb": "ยังไม่รองรับ .xlsb — Save As เป็น .xlsx",
    ".ods": "ยังไม่รองรับ .ods — Save As เป็น .xlsx", ".doc": "Word แบบเก่า (.doc) ยังไม่รองรับ — เปิดแล้ว Save As เป็น .docx",
    ".ppt": "ยังไม่รองรับ PowerPoint", ".pptx": "ยังไม่รองรับ PowerPoint",
    ".jpg": "ยังไม่รองรับรูปภาพ", ".jpeg": "ยังไม่รองรับรูปภาพ", ".png": "ยังไม่รองรับรูปภาพ",
    ".zip": "ยังไม่รองรับไฟล์ zip — แตกไฟล์ก่อน", ".rar": "ยังไม่รองรับไฟล์ rar — แตกไฟล์ก่อน",
}
ENCODINGS = ["utf-8-sig", "cp874"]  # cp874 = CSV/TXT ที่ Excel/Notepad ไทยบันทึก

# OCR (for scanned PDFs) - ใช้ OpenThai 2.1 (แม่นยำกว่า Tesseract 5-10%)
_OCR_AVAILABLE = False
_ocr_engine = None
try:
    import pypdfium2 as pdfium
    from PIL import Image
    import numpy as np
    
    # โหลด OpenThai engine
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _openthai_dir = os.path.join(_root, "runtime", "openthai")
    if os.path.exists(_openthai_dir):
        sys.path.insert(0, _openthai_dir)
        from runtime.line_engine import LineOCR
        _ocr_engine = LineOCR(_openthai_dir, threads=4)
        _OCR_AVAILABLE = True
except Exception:   # ไม่มี/โหลด OCR ไม่ได้ → ข้ามไป (PDF สแกนจะแจ้งว่ายังอ่านไม่ได้) ไม่ให้ทั้งโปรแกรมล่ม
    pass


@dataclass
class Chunk:
    path: str      # path สัมพัทธ์จากโฟลเดอร์ข้อมูล
    sheet: str     # ชื่อชีท (Excel) หรือ "" 
    row: int       # เลขแถว Excel/CSV หรือเลขบรรทัด TXT (นับจาก 1)
    kind: str      # "row" | "line"
    context: str   # หัวรายงาน / หัวข้อ ที่อยู่เหนือข้อมูล
    text: str      # ข้อความที่แสดงผลและใช้ค้นหา


def decode_bytes(raw: bytes) -> str:
    for enc in ENCODINGS:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d") if v.time() == datetime.time(0) else v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def find_header(rows, scan=15):
    """หาแถวหัวตาราง: แถวแรกที่มีช่องข้อความเยอะสุด (รองรับไฟล์ที่มีหัวรายงานก่อนตาราง)"""
    best_i, best_score = 0, -1
    for i, r in enumerate(rows[:scan]):
        cells = [c for c in r if fmt(c) != ""]
        score = sum(1 for c in cells if isinstance(c, str))
        if len(cells) >= 2 and score > best_score:
            best_i, best_score = i, score
    return best_i


def table_chunks(rows, path, sheet, row_offset=1, limit=None):
    """rows = list ของแถว (list ค่า) → chunk ละ 1 แถว โดยแปะหัวคอลัมน์ทุกช่อง"""
    rows = iter(rows)
    head = [list(r) for _, r in zip(range(15), rows)]   # อ่าน 15 แถวแรกไว้หาแถวหัวตาราง
    if not head:
        return []
    h = find_header(head)
    header = [fmt(c) or f"คอลัมน์{j+1}" for j, c in enumerate(head[h])]
    context = " ".join(fmt(c) for r in head[:h] for c in r if fmt(c))
    out = []
    def gen():
        yield from enumerate(head)
        for i, r in enumerate(rows, start=len(head)):
            yield i, list(r)
    for i, vals in gen():
        if i <= h:
            continue
        if limit is not None and len(out) >= limit:
            break
        parts, pairs = [], []
        for j, v in enumerate(vals):
            s = fmt(v)
            if s:
                name = header[j] if j < len(header) else f"คอลัมน์{j+1}"
                pairs.append((name, s))
                parts.append(f"{name}: {s}")
        # ตัดแถวหัวตารางซ้ำ (ทุกช่องค่า == ชื่อคอลัมน์) ทิ้ง — ไฟล์ Some Excel ซ้ำหัวตารางกลางไฟล์
        # ทำให้ AI เห็นเป็น "ข้อมูลสินค้า" ผิดๆ (เช่น Category: Category | Warranty: Warranty)
        if parts and all(name == val for name, val in pairs):
            continue
        if parts:
            out.append(Chunk(path, sheet, i + row_offset, "row", context, " | ".join(parts)))
    return out


def read_excel(full, rel, limit=None):
    from openpyxl import load_workbook
    wb = load_workbook(full, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        left = None if limit is None else limit - len(out)
        if left is not None and left <= 0:
            break
        out += table_chunks(ws.iter_rows(values_only=True), rel, ws.title, limit=left)
    wb.close()
    return out


def read_csv(full, rel, limit=None):
    text = decode_bytes(open(full, "rb").read())
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return table_chunks(csv.reader(io.StringIO(text), dialect), rel, "", limit=limit)


def read_text(full, rel, limit=None):
    """ข้อความ: 1 chunk ต่อ 1 บรรทัด + แปะหัวข้อของย่อหน้า และหัวเรื่องของไฟล์เป็น context"""
    lines = decode_bytes(open(full, "rb").read()).splitlines()
    title = next((l.strip() for l in lines if l.strip()), "")
    out, heading, new_para = [], "", True
    for n, line in enumerate(lines, start=1):
        s = line.strip()
        if not s:
            new_para = True
            continue
        if new_para:
            heading, new_para = s, False
        if limit is not None and len(out) >= limit:
            break
        ctx = " / ".join(x for x in (title, heading) if x and x != s)
        out.append(Chunk(rel, "", n, "line", ctx, s))
    return out


class ScannedPDF(Exception):
    """PDF ที่ไม่มีข้อความ (เป็นภาพสแกน) — ต้องใช้ OCR"""


def _split_long(text, size=500):
    """ตัดย่อหน้าที่ยาวมากเป็นท่อนๆ ตรงช่องว่าง (ภาษาไทยไม่มีจุดจบประโยค)"""
    out, cur = [], ""
    for w in text.split(" "):
        if len(cur) + len(w) > size and cur:
            out.append(cur.strip()); cur = ""
        cur += w + " "
    if cur.strip():
        out.append(cur.strip())
    return out or [text]


def read_docx(full, rel, limit=None):
    """Word: ย่อหน้า (แปะหัวข้อล่าสุดเป็น context) + ตาราง (อ่านแบบ Excel) เรียงตามลำดับในเอกสาร"""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    doc = Document(full)
    out, heading, para_no, table_no = [], "", 0, 0
    title = ""
    for el in doc.element.body.iterchildren():
        if limit is not None and len(out) >= limit:
            break
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(el, doc)
            s = " ".join(p.text.split())
            if not s:
                continue
            para_no += 1
            style = (p.style.name if p.style is not None else "") or ""
            if style.lower().startswith(("heading", "title")) or style.startswith("หัวเรื่อง"):
                heading = s
                title = title or s
            ctx = " / ".join(dict.fromkeys(x for x in (title, heading) if x and x != s))
            for part in _split_long(s):
                out.append(Chunk(rel, "", para_no, "para", ctx, part))
        elif tag == "tbl":
            table_no += 1
            rows = []
            for r in Table(el, doc).rows:
                cells, prev = [], None
                for c in r.cells:              # ช่องที่ merge ใน Word จะซ้ำกัน → ตัดซ้ำที่ติดกัน
                    t = " ".join(c.text.split())
                    if c._tc is not prev:
                        cells.append(t)
                    prev = c._tc
                rows.append(cells)
            left = None if limit is None else limit - len(out)
            for c in table_chunks(rows, rel, f"ตาราง {table_no}", limit=left):
                c.context = " / ".join(x for x in (heading, c.context) if x)
                out.append(c)
    return out


def read_pdf(full, rel, limit=None):
    """PDF ที่มีข้อความจริง: 1 chunk ≈ 1 ย่อหน้า/บรรทัด พร้อมเลขหน้า (ใช้ PDFium แบบเดียวกับ Chrome)"""
    import pypdfium2 as pdfium
    try:
        pdf = pdfium.PdfDocument(full)
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise PermissionError("PDF ติดรหัสผ่าน") from e
        raise
    out, total_chars = [], 0
    try:
        for i in range(len(pdf)):
            if limit is not None and len(out) >= limit:
                break
            tp = pdf[i].get_textpage()
            text = tp.get_text_range() or ""
            tp.close()
            total_chars += len(text.strip())
            lines = [" ".join(l.split()) for l in text.replace("\r", "\n").split("\n")]
            lines = [l for l in lines if l]
            title = lines[0] if lines else ""
            for l in lines:
                for part in _split_long(l):
                    out.append(Chunk(rel, "", i + 1, "page", f"หน้า {i + 1}" + (f" / {title}" if title != l else ""), part))
    finally:
        pdf.close()
    if total_chars == 0:
        # Scanned PDF — ลอง OCR ถ้ามี
        if _OCR_AVAILABLE:
            return _ocr_pdf(full, rel, limit)
        raise ScannedPDF()
    return out


def _ocr_pdf(full, rel, limit=None):
    """OCR PDF ภาพสแกน: แปลงเป็นภาพ → OpenThai 2.1 (ไทยแม่น 88%+)"""
    if not _OCR_AVAILABLE or _ocr_engine is None:
        raise ScannedPDF()
    
    out = []
    try:
        # แปลง PDF → ภาพ (2x zoom สำหรับ OCR ที่แม่น)
        pdf = pdfium.PdfDocument(full)
        for i in range(len(pdf)):
            if limit is not None and len(out) >= limit:
                break
            
            page = pdf[i]
            bitmap = page.render(scale=2.0)  # 2x zoom = ~192 DPI
            img = bitmap.to_pil()
            
            # OCR ด้วย OpenThai 2.1
            result = _ocr_engine.read(img)
            text = result.get("text", "")
            
            # ตัดเป็น chunks ตามบรรทัด
            lines = [" ".join(l.split()) for l in text.replace("\r", "\n").split("\n")]
            lines = [l for l in lines if l]
            title = lines[0] if lines else ""
            for l in lines:
                for part in _split_long(l):
                    out.append(Chunk(rel, "", i + 1, "page", f"หน้า {i + 1} (OCR)" + (f" / {title}" if title != l else ""), part))
    except Exception as e:
        # ถ้า OCR ล้ม → throws ScannedPDF
        raise ScannedPDF(f"OCR failed: {e}") from e
    return out


def read_file(full, rel, limit=None):
    ext = os.path.splitext(full)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return read_excel(full, rel, limit)
    if ext == ".csv":
        return read_csv(full, rel, limit)
    if ext == ".docx":
        return read_docx(full, rel, limit)
    if ext == ".pdf":
        return read_pdf(full, rel, limit)
    return read_text(full, rel, limit)
