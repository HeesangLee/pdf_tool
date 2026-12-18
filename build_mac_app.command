#!/bin/bash
# 맥용 앱(.app) 빌드: 완료되면 dist/PDF_Tool.app 이 만들어집니다.
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x ".venv/bin/python" ] || "$PY" -m venv .venv || exit 1
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -r requirements.txt pyinstaller || exit 1
.venv/bin/python -m PyInstaller --noconfirm --windowed --name PDF_Tool \
    --osx-bundle-identifier com.heesanglee.pdftool \
    --collect-all tkinterdnd2 pdf_tool_gui.py || exit 1
echo
echo "완료: dist/PDF_Tool.app"
echo "다른 맥에서 처음 열 때는 앱을 Control+클릭 → [열기]를 누르세요 (서명되지 않은 앱 경고)."
read -r -p "엔터를 누르면 닫힙니다..." _
