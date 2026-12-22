@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
%PY% -c "import pypdf, tkinterdnd2, pymupdf, pdf2docx" >nul 2>nul
if errorlevel 1 (
    echo Installing required packages...
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo [ERROR] Package install failed. Check Python / internet connection.
        pause
        exit /b 1
    )
)
start "" %PY%w pdf_tool_gui.py 2>nul || %PY% pdf_tool_gui.py
