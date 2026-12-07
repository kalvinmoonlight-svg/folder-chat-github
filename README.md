# Folder Chat — ผู้ช่วยค้นหาข้อมูลในโฟลเดอร์

[![GitHub](https://img.shields.io/badge/GitHub-folder--chat--github-blue?logo=github)](https://github.com/kalvinmoonlight-svg/folder-chat-github)
[![Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Models-yellow)](https://huggingface.co/noppanan12345/folder-chat-models)
[![Download](https://img.shields.io/badge/%F0%9F%93%A5%20Download%20Now-v1.0.0-brightgreen)](https://github.com/kalvinmoonlight-svg/folder-chat-github/releases/tag/v1.0.0)

![UI Screenshot](dev/screens/ui-chat-2026-12-04.png)

ถามข้อมูลจากไฟล์ Excel / CSV / TXT ของคุณเป็นภาษาไทย ทำงานในเครื่องทั้งหมด ไฟล์และคำถามไม่ถูกส่งออกอินเทอร์เน็ต

## ความต้องการของเครื่อง
- Windows 10/11 64-bit, RAM 16GB ขึ้นไป
- การ์ดจอ VRAM 8GB ขึ้นไป (NVIDIA / AMD / Intel Arc)
- พื้นที่ว่าง ~5GB + อินเทอร์เน็ตตอนติดตั้งครั้งแรก

## วิธีใช้ (2 options)

### 🚀 Option 1: One-Click Installer (แนะนำ)
1. ดาวน์โหลด `install-onclick.bat` จาก repo นี้
2. Double-click → setup ทั้งหมดอัตโนมัติ (clone code + download models + install Python)
3. รอ ~10-20 นาที (ขึ้นกับเน็ต)

### 🔧 Option 2: Manual Setup
1. **Clone repo:**
   ```bash
   git clone https://github.com/kalvinmoonlight-svg/folder-chat-github.git
   cd folder-chat-github
   ```
2. **ดาวน์โหลด models จาก Hugging Face:**
   - ไปที่: https://huggingface.co/noppanan12345/folder-chat-models
   - ดาวน์โหลดไฟล์ `.gguf` ทั้งหมดใส่โฟลเดอร์ `models/`
   - หรือใช้คำสั่ง: `hf download noppanan12345/folder-chat-models`
3. **รัน installer:**
   - ดับเบิลคลิก `1-ติดตั้ง.bat` (ครั้งแรกครั้งเดียว ~10-20 นาที)
4. คัดลอกไฟล์ที่ต้องการค้นหา ใส่โฟลเดอร์ `ใส่ไฟล์ตรงนี้`
5. ดับเบิลคลิก `2-เปิดใช้งาน.bat` แล้วหน้าแชทจะเปิดในเบราว์เซอร์

## ไฟล์ที่รองรับ
`.xlsx` `.xlsm` `.csv` `.txt` `.md` `.docx` `.pdf` (ข้อความอย่างเดียว)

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

## License
- Model: Apache 2.0 (Qwen3-4B-Instruct)
- llama.cpp: MIT
- Code: MIT

## Known Issues
- PDF ภาษาไทยบางไฟล์ ข้อความอาจเพี้ยน (ขึ้นกับฟอนต์/โปรแกรมที่สร้าง)
- ยังไม่รองรับ .xls / .doc เก่า (ให้ Save As เป็น .xlsx / .docx ก่อน)
- PDF ภาพสแกน (OCR) ยังไม่รองรับ