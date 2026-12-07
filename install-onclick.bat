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

:: Install huggingface_hub for model downloading
echo Installing huggingface_hub...
python -m pip install huggingface_hub >nul 2>&1

echo ✓ Git, Python, and huggingface_hub found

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
    echo Trying Python fallback method...
    
    :: Create a temporary Python script to download
    echo from huggingface_hub import hf_hub_download
    echo import os
    echo.
    echo os.makedirs("folder-chat-github\models", exist_ok=True)
    echo.
    echo # Download all .gguf files
    echo for filename in ["qwen3-4b-instruct-2507-Q4_K_M.gguf", "typhoon2.5-qwen3-4b-Q4_K_M.gguf"]:
    echo     print(f"Downloading {filename}...")
    echo     hf_hub_download(
    echo         repo_id="noppanan12345/folder-chat-models",
    echo         filename=filename,
    echo         local_dir="folder-chat-github\models"
    echo     )
    echo     print(f"✓ {filename} downloaded")
    echo.
    echo print("All models downloaded successfully!")
    
    :: Run the script
    python -c "from huggingface_hub import hf_hub_download; import os; os.makedirs('folder-chat-github\\models', exist_ok=True); [hf_hub_download(repo_id='noppanan12345/folder-chat-models', filename=f, local_dir='folder-chat-github\\models') for f in ['qwen3-4b-instruct-2507-Q4_K_M.gguf', 'typhoon2.5-qwen3-4b-Q4_K_M.gguf']]"
    
    if !errorlevel! neq 0 (
        echo.
        echo WARNING: Could not auto-download models.
        echo Please manually download from: https://huggingface.co/noppanan12345/folder-chat-models
        echo Save all .gguf files to: folder-chat-github\models\
        echo.
        pause
    )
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