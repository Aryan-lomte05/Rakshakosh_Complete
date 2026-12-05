@echo off
echo ===================================================
echo  RAKSHAKOSH OFFLINE MODEL DOWNLOADER
echo ===================================================
echo.
echo This script will download 'BAAI/bge-base-en-v1.5' to 'backend/models/'
echo strictly for AIR-GAPPED usage.
echo.
echo Requires: git lfs (for large files) or standard git (might be slow)
echo.

if not exist "backend\models" mkdir "backend\models"
cd backend\models

if exist "bge-base-en-v1.5" (
    echo [INFO] Model folder already exists. Checking for updates...
    cd bge-base-en-v1.5
    git pull
    cd ..
) else (
    echo [INFO] Cloning model repository...
    git clone https://huggingface.co/BAAI/bge-base-en-v1.5
)

echo.
echo ===================================================
echo  DOWNLOAD COMPLETE
echo  You can now copy the 'backend' folder to your Pendrive.
echo ===================================================
pause
