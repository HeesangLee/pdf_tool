#!/bin/bash
# 맥용 실행 스크립트: Finder에서 더블클릭하면 실행됩니다.
cd "$(dirname "$0")" || exit 1

PY=python3
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "[오류] python3가 없습니다. https://www.python.org 에서 macOS용 Python을 설치하세요."
    read -r -p "엔터를 누르면 닫힙니다..." _; exit 1
fi
if ! "$PY" -c "import tkinter" >/dev/null 2>&1; then
    echo "[오류] 이 Python에는 tkinter(GUI)가 없습니다."
    echo "  - Homebrew Python이면: brew install python-tk"
    echo "  - 또는 python.org 설치판 Python을 사용하세요 (tkinter 포함)."
    read -r -p "엔터를 누르면 닫힙니다..." _; exit 1
fi

# 전용 가상환경(.venv)에 패키지 설치 (시스템 Python을 건드리지 않음)
if [ ! -x ".venv/bin/python" ]; then
    echo "처음 실행: 가상환경을 만들고 패키지를 설치합니다..."
    "$PY" -m venv .venv || { read -r -p "가상환경 생성 실패. 엔터를 누르면 닫힙니다..." _; exit 1; }
fi
if ! .venv/bin/python -c "import pypdf, tkinterdnd2, pymupdf, pdf2docx" >/dev/null 2>&1; then
    .venv/bin/python -m pip install -q --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || {
        read -r -p "패키지 설치 실패. 인터넷 연결을 확인하세요. 엔터를 누르면 닫힙니다..." _; exit 1; }
fi

.venv/bin/python pdf_tool_gui.py
