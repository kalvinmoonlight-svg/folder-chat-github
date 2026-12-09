# Folder Chat — ผู้ช่วยค้นหาข้อมูลในโฟลเดอร์

[![GitHub](https://img.shields.io/badge/GitHub-folder--chat--github-blue?logo=github)](https://github.com/kalvinmoonlight-svg/folder-chat-github)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Models-yellow)](https://huggingface.co/noppanan12345/folder-chat-models)
[![Download](https://img.shields.io/badge/%F0%9F%93%A5%20Download%20Now-v1.0.0-brightgreen)](https://github.com/kalvinmoonlight-svg/folder-chat-github/releases/tag/v1.0.0)

![UI Screenshot](dev/screens/ui-chat-2026-12-04.png)

ถามข้อมูลจากไฟล์ Excel / CSV / TXT ของคุณเป็นภาษาไทย ทำงานในเครื่องทั้งหมด ไฟล์และคำถามไม่ถูกส่งออกอินเทอร์เน็ต

## 📋 ความต้องการของเครื่อง
- Windows 10/11 64-bit, RAM 16GB ขึ้นไป
- การ์ดจอ VRAM 8GB ขึ้นไป (NVIDIA / AMD / Intel Arc)
- พื้นที่ว่าง ~5GB + อินเทอร์เน็ตตอนติดตั้งครั้งแรก

### 🔤 OCR สำหรับ PDF ภาพสแกน (ไม่บังคับ)
ถ้าต้องการอ่าน PDF ภาพสแกน ต้องติดตั้ง Tesseract OCR เพิ่มเติม:
1. ดาวน์โหลดและติดตั้ง Tesseract: https://github.com/UB-Mannheim/tesseract/wiki
2. ดาวน์โหลดไฟล์ภาษาไทย: https://github.com/tesseract-ocr/tesseract/raw/main/tessdata/tha.traineddata
3. วางไฟล์ `tha.traineddata` ไปที่: `C:\Program Files\Tesseract-OCR\tessdata\`
4. Restart เครื่อง

**หมายเหตุ:** ถ้าไม่ติดตั้ง OCR → PDF ภาพสแกนจะยังอ่านไม่ได้ (แต่ PDF ที่มีข้อความยังใช้ได้ปกติ)

## 🚀 วิธีใช้งาน (3 ขั้นตอนง่าย ๆ)

### **Step 1: ดาวน์โหลด**
1. ไปที่: https://github.com/kalvinmoonlight-svg/folder-chat-github/releases/tag/v1.0.0
2. ดาวน์โหลด `FolderChat-v1.0.0.zip` (186 MB)
3. แตก ZIP → ได้โฟลเดอร์ `folder-chat`

### **Step 2: ติดตั้ง**
1. ดับเบิลคลิก `install-onclick.bat`
2. รอ ~10-20 นาที (โปรแกรมจะดาวน์โหลด models อัตโนมัติ)
3. เสร็จแล้วกด OK

### **Step 3: ใช้งาน**
1. คัดลอกไฟล์ที่ต้องการค้นหา ใส่โฟลเดอร์ `ใส่ไฟล์ตรงนี้/`
2. ดับเบิลคลิก `2-เปิดใช้งาน.bat`
3. หน้าแชทจะเปิดในเบราว์เซอร์ — ใช้งานได้เลย!

## 📁 ไฟล์ที่รองรับ
`.xlsx` `.xlsm` `.csv` `.txt` `.md` `.docx` `.pdf` (ข้อความอย่างเดียว) + **OCR สำหรับ PDF ภาพสแกน** (ถ้าติดตั้ง Tesseract)

## โมเดลที่ใช้
- Qwen3-4B-Instruct-2507 (Apache 2.0) ผ่าน llama.cpp (MIT)
- ThaiQwen / Typhoon 2.5 Qwen3-4B (ถ้ามีใน models/)

## โครงสร้างโปรเจค
```
folder-chat/
├── 1-ติดตั้ง.bat        # ติดตั้งครั้งแรก
├── 2-เปิดใช้งาน.bat     # เปิดแชท
├── app/                  # source code
│   ├── server.py         # Flask web server
│   ├── engine.py         # RAG engine
│   ├── llm.py            # llama.cpp wrapper
│   └── readers.py        # file readers
├── models/               # model weights (.gguf) — ใช้ Git LFS
├── tools/                # PowerShell scripts
│   ├── setup.ps1
│   └── chat.ps1
├── runtime/              # venv, llama binary (ไม่ commit)
├── logs/                 # log files (ไม่ commit)
└── ใส่ไฟล์ตรงนี้/          # โฟลเดอร์ให้ผู้ใช้วางไฟล์
```

## 🔗 ลิงก์สำคัญ
- **GitHub Repo**: https://github.com/kalvinmoonlight-svg/folder-chat-github
- **Hugging Face Models**: https://huggingface.co/noppanan12345/folder-chat-models
- **Release v1.0.0**: https://github.com/kalvinmoonlight-svg/folder-chat-github/releases/tag/v1.0.0

---

## 📜 License
- Model: Apache 2.0 (Qwen3-4B-Instruct)
- llama.cpp: MIT
- Code: MIT

## ⚠️ Known Issues
- PDF ภาษาไทยบางไฟล์ ข้อความอาจเพี้ยน (ขึ้นกับฟอนต์/โปรแกรมที่สร้าง)
- ยังไม่รองรับ .xls / .doc เก่า (ให้ Save As เป็น .xlsx / .docx ก่อน)
- PDF ภาพสแกน (OCR) ยังไม่รองรับ