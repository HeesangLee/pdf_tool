"""PDF 합치기 / 나누기 핵심 기능 (GUI와 분리)"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, Iterable

from pypdf import PdfReader, PdfWriter

Log = Callable[[str], None]


def _noop(_msg: str) -> None:
    pass


# ---------------------------------------------------------------- 공통
def open_pdf(path: str | os.PathLike, password: str = "") -> PdfReader:
    """PDF를 연다. 암호가 걸린 경우 password(빈 값 포함)로 해제를 시도한다."""
    reader = PdfReader(str(path))
    if reader.is_encrypted:
        if not reader.decrypt(password):
            raise ValueError(f"암호가 걸린 PDF입니다: {Path(path).name}")
    return reader


def page_count(path: str | os.PathLike) -> int:
    return len(open_pdf(path).pages)


def parse_ranges(text: str, total: int) -> list[list[int]]:
    """'1-3, 5, 8-' 형식을 0-based 페이지 인덱스 그룹 목록으로 변환.

    - 쉼표(,) 또는 세미콜론(;)으로 그룹 구분
    - 'a-b' 범위, 'a-' 는 a부터 끝까지, '-b' 는 처음부터 b까지
    - 빈 문자열이면 전체 페이지 한 그룹
    """
    text = (text or "").strip()
    if not text:
        return [list(range(total))]
    groups: list[list[int]] = []
    for token in re.split(r"[,;]", text):
        token = token.strip().replace(" ", "")
        if not token:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)", token)
        if m:
            start = int(m.group(1)) if m.group(1) else 1
            end = int(m.group(2)) if m.group(2) else total
        elif token.isdigit():
            start = end = int(token)
        else:
            raise ValueError(f"페이지 범위 형식이 잘못되었습니다: '{token}'")
        if start < 1 or end > total or start > end:
            raise ValueError(f"페이지 범위 '{token}'가 문서 범위(1~{total})를 벗어납니다.")
        groups.append(list(range(start - 1, end)))
    if not groups:
        raise ValueError("페이지 범위가 비어 있습니다.")
    return groups


def collect_pdfs(paths: Iterable[str], recursive: bool = False) -> list[str]:
    """파일/폴더 경로 목록에서 PDF 파일만 골라 반환. 폴더는 내부 PDF를 이름순으로 펼친다."""
    result: list[str] = []
    for p in paths:
        p = str(p).strip().strip("{}").strip('"')
        if not p:
            continue
        path = Path(p)
        if path.is_dir():
            it = path.rglob("*") if recursive else path.iterdir()
            files = sorted(
                (f for f in it if f.is_file() and f.suffix.lower() == ".pdf"),
                key=lambda f: _natural_key(str(f)),
            )
            result.extend(str(f) for f in files)
        elif path.is_file() and path.suffix.lower() == ".pdf":
            result.append(str(path))
    # 중복 제거(순서 유지)
    seen: set[str] = set()
    uniq = []
    for f in result:
        key = os.path.normcase(os.path.abspath(f))
        if key not in seen:
            seen.add(key)
            uniq.append(f)
    return uniq


def _natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def unique_path(path: Path, overwrite: bool) -> Path:
    if overwrite or not path.exists():
        return path
    stem, suffix, i = path.stem, path.suffix, 1
    while True:
        cand = path.with_name(f"{stem} ({i}){suffix}")
        if not cand.exists():
            return cand
        i += 1


# ---------------------------------------------------------------- 합치기
def merge_pdfs(
    items: list[tuple[str, str]],
    output: str,
    add_bookmarks: bool = True,
    log: Log = _noop,
    progress: Callable[[int, int], None] | None = None,
) -> str:
    """items: [(파일경로, 페이지범위문자열)] 순서대로 합쳐 output에 저장."""
    if not items:
        raise ValueError("합칠 파일이 없습니다.")
    writer = PdfWriter()
    total_pages = 0
    for idx, (path, rng) in enumerate(items, 1):
        reader = open_pdf(path)
        n = len(reader.pages)
        pages = [i for g in parse_ranges(rng, n) for i in g]
        first_out_index = len(writer.pages)
        for i in pages:
            writer.add_page(reader.pages[i])
        if add_bookmarks and pages:
            writer.add_outline_item(Path(path).stem, first_out_index)
        total_pages += len(pages)
        log(f"[{idx}/{len(items)}] {Path(path).name}  →  {len(pages)}쪽 추가")
        if progress:
            progress(idx, len(items))
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        writer.write(f)
    log(f"완료: {out}  (총 {total_pages}쪽)")
    return str(out)


# ---------------------------------------------------------------- 나누기
SPLIT_EACH = "each"      # 한 쪽씩
SPLIT_EVERY = "every"    # N쪽 단위
SPLIT_RANGES = "ranges"  # 범위 지정


def split_pdf(
    path: str,
    out_dir: str,
    mode: str = SPLIT_EACH,
    every_n: int = 1,
    ranges: str = "",
    name_pattern: str = "{name}_{part}",
    overwrite: bool = False,
    log: Log = _noop,
) -> list[str]:
    """PDF 하나를 나눠 out_dir에 저장하고 생성된 파일 경로 목록을 반환.

    name_pattern 사용 가능 항목: {name} 원본파일명, {part} 순번,
    {start} 시작쪽, {end} 끝쪽, {pages} '3' 또는 '3-5'
    """
    reader = open_pdf(path)
    total = len(reader.pages)
    if mode == SPLIT_EACH:
        groups = [[i] for i in range(total)]
    elif mode == SPLIT_EVERY:
        if every_n < 1:
            raise ValueError("N은 1 이상이어야 합니다.")
        groups = [list(range(i, min(i + every_n, total))) for i in range(0, total, every_n)]
    elif mode == SPLIT_RANGES:
        if not ranges.strip():
            raise ValueError("나눌 페이지 범위를 입력하세요. 예: 1-3, 4-7, 8-")
        groups = parse_ranges(ranges, total)
    else:
        raise ValueError(f"알 수 없는 분할 방식: {mode}")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    width = max(2, len(str(len(groups))))
    pwidth = len(str(total))
    name = Path(path).stem
    created: list[str] = []
    for part, g in enumerate(groups, 1):
        writer = PdfWriter()
        for i in g:
            writer.add_page(reader.pages[i])
        start, end = g[0] + 1, g[-1] + 1
        pages = f"{start:0{pwidth}d}" if start == end else f"{start:0{pwidth}d}-{end:0{pwidth}d}"
        fname = name_pattern.format(
            name=name, part=f"{part:0{width}d}", start=start, end=end, pages=pages
        )
        fname = re.sub(r'[\\/:*?"<>|]', "_", fname)
        target = unique_path(out / f"{fname}.pdf", overwrite)
        with open(target, "wb") as f:
            writer.write(f)
        created.append(str(target))
    log(f"{Path(path).name}: {total}쪽 → {len(created)}개 파일  ({out})")
    return created


# ---------------------------------------------------------------- 변환 (Word / SVG)
# 변환 기능은 PyMuPDF(pymupdf)와 pdf2docx가 필요하다. 없으면 합치기·나누기는 그대로 쓸 수 있다.
def conversion_missing() -> list[str]:
    """설치되지 않은 변환용 패키지 이름 목록."""
    missing = []
    try:
        import pymupdf  # noqa: F401
    except ImportError:
        try:
            import fitz  # noqa: F401  (구버전 PyMuPDF)
        except ImportError:
            missing.append("pymupdf")
    try:
        import pdf2docx  # noqa: F401
    except ImportError:
        missing.append("pdf2docx")
    return missing


def _pymupdf():
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf  # type: ignore
    return pymupdf


def _open_mupdf(path: str, password: str = ""):
    doc = _pymupdf().open(path)
    if doc.needs_pass and not doc.authenticate(password):
        doc.close()
        raise ValueError(f"암호가 걸린 PDF입니다: {Path(path).name}")
    return doc


def convert_to_svg(
    path: str,
    out_dir: str,
    ranges: str = "",
    text_as_path: bool = True,
    overwrite: bool = False,
    log: Log = _noop,
) -> list[str]:
    """PDF의 각 페이지를 SVG 파일로 저장. ranges가 비면 전체 페이지."""
    doc = _open_mupdf(path)
    try:
        total = doc.page_count
        pages = [i for g in parse_ranges(ranges, total) for i in g]
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        width = len(str(total))
        name = Path(path).stem
        created = []
        for i in pages:
            svg = doc[i].get_svg_image(text_as_path=text_as_path)
            target = unique_path(out / f"{name}_p{i + 1:0{width}d}.svg", overwrite)
            target.write_text(svg, encoding="utf-8")
            created.append(str(target))
        log(f"{Path(path).name}: SVG {len(created)}개 저장  ({out})")
        return created
    finally:
        doc.close()


def convert_to_docx(
    path: str,
    out_path: str,
    ranges: str = "",
    log: Log = _noop,
) -> str:
    """PDF를 Word(.docx)로 변환. 레이아웃은 근사치이며, 스캔 PDF는 그림으로만 들어간다."""
    import logging

    from pdf2docx import Converter

    total = page_count(path)
    pages = None if not ranges.strip() else [i for g in parse_ranges(ranges, total) for i in g]
    doc = _open_mupdf(path)
    try:
        check = pages if pages is not None else range(total)
        has_text = any(doc[i].get_text("text").strip() for i in check)
    finally:
        doc.close()
    if not has_text:
        log(f"주의: {Path(path).name}에는 글자 정보가 없습니다(스캔본 등). Word에는 그림으로만 들어갑니다.")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    logging.disable(logging.INFO)  # pdf2docx의 페이지별 진행 로그 숨김
    try:
        cv = Converter(path)
        try:
            cv.convert(str(out), pages=pages)
        finally:
            cv.close()
    finally:
        logging.disable(logging.NOTSET)
    n = total if pages is None else len(pages)
    log(f"{Path(path).name}: Word 변환 완료 ({n}쪽)  →  {out}")
    return str(out)
