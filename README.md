# PDF 합치기 · 나누기 (pdf_tool)

Windows와 macOS에서 모두 동작합니다.

## 다운로드
### 방법 1. ZIP으로 받기 (가장 간단)
1. 이 페이지 위쪽의 초록색 **[<> Code]** 버튼 → **[Download ZIP]**
   - 바로 받기: https://github.com/HeesangLee/pdf_tool/archive/refs/heads/main.zip
2. 받은 `pdf_tool-main.zip`의 압축을 원하는 폴더에 풉니다.
3. 아래 [실행](#실행) 방법대로 실행합니다.

### 방법 2. git으로 받기 (업데이트가 편함)
```
git clone https://github.com/HeesangLee/pdf_tool.git
cd pdf_tool
```
새 버전이 올라오면 폴더에서 `git pull` 한 번으로 최신 버전이 됩니다.

### 방법 3. 실행 파일 받기 (Python 설치 불필요)
- 오른쪽 **Releases**에 실행 파일이 올라와 있으면 내려받아 바로 실행하세요.
  - Windows: `PDF_Tool.exe` / macOS: `PDF_Tool.app` (zip)
- Releases가 비어 있으면 방법 1·2로 받은 뒤 직접 빌드할 수 있습니다 (`build_exe.bat` / `build_mac_app.command`).

## 실행
### Windows
- `run.bat` 더블클릭 → 필요한 패키지(pypdf, tkinterdnd2)가 없으면 자동 설치 후 실행
- 필요: Python 3.9 이상 (기본 설치에 tkinter 포함)

### macOS
- `run_mac.command` 더블클릭 → 처음 한 번 폴더 안에 가상환경(`.venv`)을 만들고 패키지 설치 후 실행
  - 더블클릭이 안 되면 터미널에서 `chmod +x run_mac.command` 후 다시 시도
  - "확인되지 않은 개발자" 경고가 뜨면 Control+클릭 → [열기]
- 필요: Python 3.9 이상, **tkinter 포함**
  - python.org 설치판: 포함되어 있음
  - Homebrew Python: `brew install python-tk` 추가 설치 필요

### 공통 (직접 실행)
```
pip install -r requirements.txt
python pdf_tool_gui.py
```

## 파일 구성
| 파일 | 내용 |
|---|---|
| `pdf_tool_gui.py` | GUI (tkinter + 끌어다 놓기) |
| `pdf_core.py` | 합치기/나누기 핵심 기능 (GUI 없이 다른 스크립트에서 import 가능) |
| `run.bat` | (Windows) 패키지 확인·설치 후 실행 |
| `build_exe.bat` | (Windows) PyInstaller로 `dist\PDF_Tool.exe` 단일 실행파일 생성 |
| `run_mac.command` | (macOS) 가상환경 준비 후 실행 |
| `build_mac_app.command` | (macOS) PyInstaller로 `dist/PDF_Tool.app` 생성 |
| `requirements.txt` | pypdf, tkinterdnd2 |

## 합치기 탭
- 파일·폴더를 목록에 끌어다 놓기, 또는 [파일 추가]/[폴더 추가]
  - 폴더는 안의 PDF를 이름순(숫자 인식: 2 → 10 순)으로 추가, 옵션으로 하위 폴더 포함
- 순서 변경: 위로/아래로/맨 위로/맨 아래로/이름순 정렬, 여러 개 선택 가능 (Delete 키로 삭제, 맥은 delete 키)
- 페이지 범위: 행 더블클릭 또는 [범위 지정] → `1-3, 5, 8-` 형식 (비우면 전체)
- 파일명으로 책갈피(목차) 자동 생성 옵션

## 나누기 탭
- 여러 PDF를 한 번에 처리
- 방식: 한 쪽씩 / N쪽씩 묶어서 / 범위 지정(`1-3, 4-7, 8-` → 쉼표마다 파일 1개)
- 저장: 원본 폴더 안 `파일명_분할` 폴더(기본) 또는 지정 폴더(폴더를 입력칸에 끌어다 놓기 가능)
- 파일명 규칙: `{name}` 원본이름, `{part}` 순번(01, 02…), `{pages}` 쪽(3 또는 3-5),
  `{start}` / `{end}` 시작/끝쪽. 기본값 `{name}_p{pages}` → `보고서_p03.pdf`, `보고서_p04-06.pdf`

## 참고
- 암호가 걸린 PDF는 열 수 없다고 표시됩니다 (보기 암호 없이 열리는 PDF는 처리됨).
- tkinterdnd2가 없으면 끌어다 놓기만 꺼지고 버튼으로는 그대로 사용할 수 있습니다.
- exe는 Windows에서, .app은 맥에서 각각 빌드해야 합니다 (교차 빌드 불가).
