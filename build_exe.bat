@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
%PY% -m pip install -r requirements.txt pyinstaller
%PY% -m PyInstaller --noconfirm --onefile --windowed --name PDF_Tool --collect-all tkinterdnd2 pdf_tool_gui.py
echo.
echo Done: dist\PDF_Tool.exe
pause
