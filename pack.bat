@echo off
echo 正在打包为EXE...
pyinstaller --onefile --windowed --add-data "normal1.png;." --add-data "normal2.png;." oc.py
if %errorlevel% neq 0 (
    echo 打包失败，请检查PyInstaller是否正确安装。
    pause
    exit /b %errorlevel%
)
echo 打包成功！可执行文件在dist文件夹中。
pause