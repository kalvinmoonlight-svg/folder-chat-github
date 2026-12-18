"""สร้างไฟล์ทดสอบ SSD (ข้อมูลสมมติทั้งหมด — แทน jib_Corsair_60.xlsx เดิมที่ดึงมาจากเว็บร้านจริง)
รัน: python dev/tests/make_ssd_data.py  → dev/test_data/SSD_ตัวอย่าง.xlsx"""
import os
import openpyxl

ROWS = [
    ("1 TB SSD CORSAIR MP600 ELITE NVMe M.2 2280", "1 TB SSD", 3290, "มีสินค้า", "SSD-1001"),
    ("2 TB SSD CORSAIR MP600 PRO LPX NVMe M.2 2280", "2 TB SSD", 5490, "สินค้าหมดชั่วคราว", "SSD-1002"),
    ("1 TB PORTABLE SSD CORSAIR EX100U", "1 TB PORTABLE SSD", 3190, "มีสินค้า", "SSD-1003"),
    ("500 GB SSD KINGSTON NV3 NVMe M.2 2280", "500 GB SSD", 1290, "มีสินค้า", "SSD-1004"),
    ("1 TB SSD SAMSUNG 990 EVO PLUS NVMe M.2 2280", "1 TB SSD", 3390, "มีสินค้า", "SSD-1005"),
    ("2 TB SSD WD BLACK SN850X NVMe M.2 2280", "2 TB SSD", 6290, "สินค้าหมดชั่วคราว", "SSD-1006"),
]

out = os.path.join(os.path.dirname(__file__), "..", "test_data", "SSD_ตัวอย่าง.xlsx")
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Sheet1"
ws.append(["ชื่อสินค้า", "ประเภท", "ราคา (บาท)", "สถานะ", "รหัสสินค้า"])
for r in ROWS:
    ws.append(list(r))
wb.save(out)
print("saved", os.path.normpath(out))
