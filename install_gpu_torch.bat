@echo off
setlocal
echo ===================================================
echo  RAKSHAKOSH GPU DRIVER INSTALLER
echo ===================================================
echo.
echo Detected: Torch CPU Version (Slow)
echo Upgrading to: Torch CUDA Version (FAST GPU)
echo.
echo This requires Internet. It will download ~2.5GB.
echo.

REM Robust path resolution using script directory
set BASE_DIR=%~dp0
set PYTHON_BIN=%BASE_DIR%env\python\Scripts\python.exe

echo [INFO] Target Python: %PYTHON_BIN%

if not exist "%PYTHON_BIN%" (
    echo [ERROR] Bundled Python not found at:
    echo %PYTHON_BIN%
    echo.
    echo Please verify your 'env' folder structure.
    pause
    exit /b
)

echo [1/3] Uninstalling CPU Torch...
"%PYTHON_BIN%" -m pip uninstall -y torch torchvision torchaudio

echo [2/3] Installing GPU Torch (CUDA 12.4)...
"%PYTHON_BIN%" -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124

echo.
echo [3/3] Verifying...
"%PYTHON_BIN%" -c "import torch; print('CUDA Available:', torch.cuda.is_available())"

echo.
echo ===================================================
echo  UPGRADE COMPLETE
echo  Now run 'run_rakshakosh.bat' for GPU Speed!
echo ===================================================
pause
