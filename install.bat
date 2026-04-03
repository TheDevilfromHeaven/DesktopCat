@echo off
echo 正在安装所需Python库...
python -m pip install requests pillow pyinstaller
if %errorlevel% neq 0 (
    echo 安装失败，请确保已安装Python和pip。
    pause
    exit /b %errorlevel%
)
echo 安装完成！
pause