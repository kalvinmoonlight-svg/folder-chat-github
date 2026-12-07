"""หา/แปลงวันที่ในข้อความ: 2026-12-15, 15 ธ.ค. 2569, 15 ธันวาคม, 15/12/69, วันนี้, พรุ่งนี้"""
import datetime as dt, re

_MONTHS = {
    "มกราคม": 1, "กุมภาพันธ์": 2, "มีนาคม": 3, "เมษายน": 4, "พฤษภาคม": 5, "มิถุนายน": 6,
    "กรกฎาคม": 7, "สิงหาคม": 8, "กันยายน": 9, "ตุลาคม": 10, "พฤศจิกายน": 11, "ธันวาคม": 12,
    "ม.ค": 1, "ก.พ": 2, "มี.ค": 3, "เม.ย": 4, "พ.ค": 5, "มิ.ย": 6,
    "ก.ค": 7, "ส.ค": 8, "ก.ย": 9, "ต.ค": 10, "พ.ย": 11, "ธ.ค": 12,
}
_alts = "|".join(re.escape(k) for k in sorted(_MONTHS, key=len, reverse=True))
ISO = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
THAI = re.compile(r"(?<!\d)(\d{1,2})\s*(" + _alts + r")\.?\s*(\d{4}|\d{2}(?!\d))?")
SLASH = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
TH_WEEKDAY = ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี", "วันศุกร์", "วันเสาร์", "วันอาทิตย์"]
TH_MONTH_FULL = ["", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
                 "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]


def _year(y, default):
    if y is None:
        return default
    y = int(y)
    if y < 100:                      # 69 → 2569 (พ.ศ.) , 26 → 2026
        y = 2500 + y - 543 if y >= 50 else 2000 + y
    elif y > 2400:                   # พ.ศ. → ค.ศ.
        y -= 543
    return y


def _mk(y, m, d):
    try:
        return dt.date(y, m, d)
    except (ValueError, TypeError):
        return None


def find_dates(text, default_year=None):
    """คืนรายการวันที่ (เรียงตามที่เจอ) ถ้า default_year=None จะข้ามวันที่ที่ไม่มีปี"""
    found = []
    for m in ISO.finditer(text):
        found.append((m.start(), _mk(int(m.group(1)), int(m.group(2)), int(m.group(3)))))
    for m in THAI.finditer(text):
        y = _year(m.group(3), default_year)
        if y:
            found.append((m.start(), _mk(y, _MONTHS[m.group(2)], int(m.group(1)))))
    for m in SLASH.finditer(text):
        y = _year(m.group(3), default_year)
        if y:
            found.append((m.start(), _mk(y, int(m.group(2)), int(m.group(1)))))
    return [d for _, d in sorted(found, key=lambda x: x[0]) if d]


def question_date(q, today):
    if "วันนี้" in q:
        return today
    if "พรุ่งนี้" in q:
        return today + dt.timedelta(days=1)
    if "เมื่อวาน" in q:
        return today - dt.timedelta(days=1)
    ds = find_dates(q, today.year)
    return ds[0] if ds else None


def thai_long(d):
    return f"{TH_WEEKDAY[d.weekday()]}ที่ {d.day} {TH_MONTH_FULL[d.month]} {d.year} ({d.isoformat()})"
