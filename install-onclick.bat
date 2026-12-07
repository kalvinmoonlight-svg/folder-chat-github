@echo off
setlocal enabledelayedexpansion

echo ========================================
echo FolderChat - One-Click Installer
echo ========================================
echo.

:: STEP 1: Check prerequisites
echo [1/5] Checking prerequisites...

:: Check if Git is installed
git --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Git not found. Please install Git from https://git-scm.com
    pause
    exit /b 1
)

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

echo ✓ Git and Python found

:: STEP 2: Clone GitHub repo
echo.
echo [2/5] Downloading code from GitHub...
if exist "folder-chat-github" (
    echo Folder already exists. Skipping clone...
) else (
    git clone https://github.com/kalvinmoonlight-svg/folder-chat-github.git folder-chat-github
    if !errorlevel! neq 0 (
        echo ERROR: Failed to clone repository
        pause
        exit /b 1
    )
)

echo ✓ Code downloaded

:: STEP 3: Download models from Hugging Face
echo.
echo [3/5] Downloading model weights from Hugging Face (4.7GB)...
echo This may take a while depending on your internet speed...

if not exist "folder-chat-github\models" mkdir "folder-chat-github\models"

:: Try using huggingface-cli if available
huggingface-cli download noppanan12345/folder-chat-models --local-dir "folder-chat-github\models" >nul 2>&1
if !errorlevel! neq 0 (
    echo.
    echo WARNING: Could not auto-download models.
    echo Please manually download from: https://huggingface.co/noppanan12345/folder-chat-models
    echo Save all .gguf files to: folder-chat-github\models\
    echo.
    pause
)

echo ✓ Models downloaded (or manual download required)

:: STEP 4: Setup Python environment
echo.
echo [4/5] Setting up Python environment...

cd folder-chat-github

:: Create virtual environment if it doesn't exist
if not exist "runtime\venv" (
    echo Creating virtual environment...
    python -m venv runtime\venv
    if !errorlevel! neq 0 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
)

:: Activate venv and install dependencies
call runtime\venv\Scripts\activate.bat

echo Installing dependencies...
python -m pip install --upgrade pip >nul 2>&1
python -m pip install -r requirements.txt >nul 2>&1

if !errorlevel! neq 0 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo ✓ Python environment ready

:: STEP 5: Done!
echo.
echo ========================================
echo ✓ Installation complete!
echo ========================================
echo.
echo Next steps:
echo 1. Copy your files to: folder-chat-github\ใส่ไฟล์ตรงนี้\
echo 2. Double-click: 2-เปิดใช้งาน.bat
echo.
pause