"""สร้างไฟล์ zip สำหรับส่งให้คนอื่นทดสอบ — ใส่เฉพาะไฟล์โปรแกรม แล้วตรวจซ้ำว่าไม่มีข้อมูลส่วนตัวหลุด
  python dev/make_release.py   → dev/release/FolderChat-YYYY-MM-DD.zip
"""
import datetime, hashlib, os, sys, zipfile
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = "ใส่ไฟล์ตรงนี้"
INCLUDE_FILES = ["1-ติดตั้ง.bat", "2-เปิดใช้งาน.bat", "install-onclick.bat", "อ่านก่อน.txt", "LICENSE", "THIRD_PARTY_NOTICES.md"]
INCLUDE_DIRS = ["app", "tools"]
FORBIDDEN = ["runtime/", "models/", "logs/", "dev/", "_to_delete/", "index.db", "chat_history", "__pycache__", ".pyc", ".gguf"]
MAX_MB = 5

out_dir = os.path.join(ROOT, "dev", "release"); os.makedirs(out_dir, exist_ok=True)
name = f"FolderChat-{datetime.datetime.now():%Y-%m-%d-%H%M}"
zpath = os.path.join(out_dir, name + ".zip")

entries = []
for f in INCLUDE_FILES:
    full = os.path.join(ROOT, f)
    if not os.path.isfile(full):
        sys.exit(f"ERROR: missing {f}")
    entries.append((full, f))
for d in INCLUDE_DIRS:
    for base, dirs, files in os.walk(os.path.join(ROOT, d)):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in files:
            if f.endswith(".pyc"):
                continue
            full = os.path.join(base, f)
            entries.append((full, os.path.relpath(full, ROOT).replace(os.sep, "/")))

with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:   # Python เขียนชื่อไฟล์ภาษาไทยเป็น UTF-8 ให้เอง
    for full, arc in entries:
        z.write(full, f"{name}/{arc}")
    z.writestr(zipfile.ZipInfo(f"{name}/{DATA_DIR}/"), "")       # โฟลเดอร์ว่างสำหรับใส่ไฟล์

# ---- ตรวจซ้ำจาก zip จริง
problems = []
with zipfile.ZipFile(zpath) as z:
    names = z.namelist()
    for n in names:
        rel = n.split("/", 1)[1] if "/" in n else n
        if any(bad in rel for bad in FORBIDDEN):
            problems.append(f"มีไฟล์ต้องห้าม: {rel}")
        if rel.startswith(DATA_DIR + "/") and rel != DATA_DIR + "/":
            problems.append(f"มีไฟล์ข้อมูลผู้ใช้: {rel}")
    must = [f"{name}/{f}" for f in INCLUDE_FILES] + [f"{name}/app/server.py", f"{name}/tools/setup.ps1", f"{name}/{DATA_DIR}/"]
    problems += [f"ไม่มีไฟล์จำเป็น: {m}" for m in must if m not in names]
    bad = z.testzip()
    if bad:
        problems.append(f"zip เสีย: {bad}")
mb = os.path.getsize(zpath) / 1024 / 1024
if mb > MAX_MB:
    problems.append(f"zip ใหญ่ผิดปกติ ({mb:.1f} MB) — อาจมีไฟล์หลุดเข้าไป")

print(f"{len(names)} รายการใน zip:")
for n in names:
    print("  ", n)
sha = hashlib.sha256(open(zpath, "rb").read()).hexdigest()
if problems:
    os.replace(zpath, zpath + ".BAD")
    print("\n❌ ไม่ผ่าน — ห้ามส่งไฟล์นี้:"); [print("  -", p) for p in problems]
    sys.exit(1)
print(f"\n✅ ผ่าน: {zpath}\n   ขนาด {mb:.2f} MB | SHA-256 {sha}")
