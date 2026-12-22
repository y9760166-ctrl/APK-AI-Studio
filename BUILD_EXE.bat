@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 pause & exit /b 1
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "APK_AI_Studio" apk_ai_studio.py
if errorlevel 1 pause & exit /b 1
echo.
echo EXE נוצר בתיקיית dist
pause
