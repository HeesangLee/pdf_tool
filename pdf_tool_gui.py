"""PDF 합치기 · 나누기 GUI

실행: python pdf_tool_gui.py
필요 패키지: pypdf (필수), tkinterdnd2 (끌어다 놓기용, 없으면 버튼으로만 추가)
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import pdf_core as core

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_OK = True
except Exception:  # 패키지가 없거나 tkdnd 로드 실패
    DND_OK = False

APP_TITLE = "PDF 합치기 · 나누기"
PAD = 6
IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

# 운영체제별 한글 글꼴·테마
if IS_WIN:
    UI_FONT, BASE_SIZE, THEME = "맑은 고딕", 9, "vista"
elif IS_MAC:
    UI_FONT, BASE_SIZE, THEME = "Apple SD Gothic Neo", 13, "aqua"
else:
    UI_FONT, BASE_SIZE, THEME = "Noto Sans CJK KR", 10, "clam"


def open_folder(path: str) -> None:
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title(APP_TITLE)
        root.geometry("1000x800")
        root.minsize(900, 760)

        self.msg_q: queue.Queue = queue.Queue()
        self.busy = False

        style = ttk.Style()
        try:
            style.theme_use(THEME)
        except tk.TclError:
            pass
        style.configure("Accent.TButton", font=(UI_FONT, BASE_SIZE + 1, "bold"), padding=(14, 6))
        style.configure("Treeview", rowheight=24)

        self._build_bottom()  # 진행률·로그를 먼저 아래쪽에 고정
        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=PAD, pady=(PAD, 0))
        self.merge_tab = ttk.Frame(self.nb, padding=PAD)
        self.split_tab = ttk.Frame(self.nb, padding=PAD)
        self.convert_tab = ttk.Frame(self.nb, padding=PAD)
        self.nb.add(self.merge_tab, text="  PDF 합치기  ")
        self.nb.add(self.split_tab, text="  PDF 나누기  ")
        self.nb.add(self.convert_tab, text="  PDF 변환 (Word·SVG)  ")

        self._build_merge_tab()
        self._build_split_tab()
        self._build_convert_tab()

        if not DND_OK:
            self.log("※ tkinterdnd2가 설치되지 않아 끌어다 놓기는 꺼져 있습니다. "
                     "'pip install tkinterdnd2' 후 다시 실행하세요. (버튼으로는 추가 가능)")
        root.after(100, self._poll_queue)

    # ================================================================ 공통 UI
    def _build_bottom(self):
        bottom = ttk.Frame(self.root, padding=(PAD, PAD))
        bottom.pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.pack(fill="x")
        log_frame = ttk.Frame(bottom)
        log_frame.pack(fill="both", expand=True, pady=(PAD, 0))
        self.log_text = tk.Text(log_frame, height=5, wrap="word", state="disabled",
                                font=(UI_FONT, BASE_SIZE))
        sb = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def log(self, msg: str):
        self.msg_q.put(("log", msg))

    def _poll_queue(self):
        try:
            while True:
                kind, val = self.msg_q.get_nowait()
                if kind == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", f"{datetime.now():%H:%M:%S}  {val}\n")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
                elif kind == "progress":
                    done, total = val
                    self.progress.configure(maximum=max(total, 1), value=done)
                elif kind == "done":
                    self.busy = False
                    self._set_buttons_state("normal")
                    title, text, folder = val
                    if folder and messagebox.askyesno(title, f"{text}\n\n저장 폴더를 열까요?"):
                        open_folder(folder)
                elif kind == "error":
                    self.busy = False
                    self._set_buttons_state("normal")
                    messagebox.showerror("오류", val)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _set_buttons_state(self, state: str):
        for b in (self.merge_btn, self.split_btn, self.convert_btn):
            b.configure(state=state)

    def _run_bg(self, func):
        if self.busy:
            return
        self.busy = True
        self._set_buttons_state("disabled")
        self.progress.configure(value=0)

        def worker():
            try:
                func()
            except Exception as e:  # noqa: BLE001
                self.log(f"오류: {e}")
                self.msg_q.put(("error", str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _register_drop(self, widget, callback):
        if not DND_OK:
            return
        widget.drop_target_register(DND_FILES)
        widget.dnd_bind("<<Drop>>", lambda e: (callback(list(self.root.tk.splitlist(e.data))), e.action)[1])

    @staticmethod
    def _make_tree(parent, columns, headings, widths, anchors):
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended", height=6)
        for c, h, w, a in zip(columns, headings, widths, anchors):
            tree.heading(c, text=h)
            tree.column(c, width=w, anchor=a, stretch=(c == "path"))
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return frame, tree

    @staticmethod
    def _pages_text(path: str) -> str:
        try:
            return str(core.page_count(path))
        except Exception:
            return "열 수 없음"

    # ================================================================ 합치기 탭
    def _build_merge_tab(self):
        t = self.merge_tab
        hint = "PDF 파일이나 폴더를 아래 목록에 끌어다 놓거나 [파일 추가]/[폴더 추가]를 누르세요. " \
               "목록 순서대로 합쳐집니다. '페이지 범위'를 더블클릭하면 수정할 수 있습니다 (비우면 전체)."
        ttk.Label(t, text=hint, foreground="#555", wraplength=900).pack(anchor="w", pady=(0, PAD))

        mid = ttk.Frame(t)
        mid.pack(fill="both", expand=True)
        tree_frame, self.m_tree = self._make_tree(
            mid,
            ("no", "name", "pages", "range", "path"),
            ("No", "파일명", "쪽수", "페이지 범위", "경로"),
            (45, 240, 70, 130, 380),
            ("center", "w", "center", "center", "w"),
        )
        self.m_tree.bind("<Double-1>", self._m_edit_range)
        for key in ("<Delete>", "<BackSpace>"):  # 맥의 delete 키는 BackSpace
            self.m_tree.bind(key, lambda e: self._m_remove())
        self._register_drop(self.m_tree, self._m_add_paths)
        self._register_drop(t, self._m_add_paths)

        btns = ttk.Frame(mid, padding=(PAD, 0, 0, 0))
        btns.pack(side="right", fill="y")
        tree_frame.pack(side="left", fill="both", expand=True)
        for text, cmd in (
            ("파일 추가", self._m_add_files),
            ("폴더 추가", self._m_add_folder),
            (None, None),
            ("▲ 위로", lambda: self._m_move(-1)),
            ("▼ 아래로", lambda: self._m_move(1)),
            ("맨 위로", lambda: self._m_move_edge(top=True)),
            ("맨 아래로", lambda: self._m_move_edge(top=False)),
            ("이름순 정렬", self._m_sort),
            (None, None),
            ("범위 지정", self._m_edit_range_selected),
            ("선택 삭제", self._m_remove),
            ("모두 지우기", self._m_clear),
        ):
            if text is None:
                ttk.Separator(btns).pack(fill="x", pady=PAD)
            else:
                ttk.Button(btns, text=text, command=cmd, width=14).pack(fill="x", pady=1)

        opts = ttk.LabelFrame(t, text="옵션", padding=PAD)
        opts.pack(fill="x", pady=(PAD, 0))
        self.m_bookmark = tk.BooleanVar(value=True)
        self.m_recursive = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="파일명으로 책갈피(목차) 만들기", variable=self.m_bookmark).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(opts, text="폴더 추가 시 하위 폴더 포함", variable=self.m_recursive).grid(row=0, column=1, sticky="w", padx=20)

        ttk.Label(opts, text="저장 파일:").grid(row=1, column=0, sticky="w", pady=(PAD, 0))
        self.m_output = tk.StringVar()
        out_row = ttk.Frame(opts)
        out_row.grid(row=2, column=0, columnspan=3, sticky="ew")
        opts.columnconfigure(2, weight=1)
        ttk.Entry(out_row, textvariable=self.m_output).pack(side="left", fill="x", expand=True)
        ttk.Button(out_row, text="찾아보기", command=self._m_browse_output).pack(side="left", padx=(PAD, 0))

        self.merge_btn = ttk.Button(t, text="PDF 합치기", style="Accent.TButton", command=self._m_run)
        # 아래쪽(버튼→옵션)부터 자리를 잡고 목록은 남는 공간을 쓰도록 배치
        for w in (mid, opts):
            w.pack_forget()
        self.merge_btn.pack(side="bottom", anchor="e", pady=(PAD, 0))
        opts.pack(side="bottom", fill="x", pady=(PAD, 0))
        mid.pack(side="top", fill="both", expand=True)

    def _m_add_paths(self, paths):
        files = core.collect_pdfs(paths, recursive=self.m_recursive.get())
        if not files:
            self.log("추가할 PDF가 없습니다.")
            return
        for f in files:
            self.m_tree.insert("", "end", values=("", Path(f).name, self._pages_text(f), "", f))
        self._m_renumber()
        if not self.m_output.get().strip():
            first = Path(self.m_tree.set(self.m_tree.get_children()[0], "path"))
            self.m_output.set(str(first.parent / f"합친파일_{datetime.now():%Y%m%d_%H%M}.pdf"))
        self.log(f"합치기 목록에 {len(files)}개 추가")

    def _m_add_files(self):
        files = filedialog.askopenfilenames(title="합칠 PDF 선택", filetypes=[("PDF", "*.pdf"), ("모든 파일", "*.*")])
        if files:
            self._m_add_paths(files)

    def _m_add_folder(self):
        d = filedialog.askdirectory(title="PDF가 있는 폴더 선택")
        if d:
            self._m_add_paths([d])

    def _m_renumber(self):
        for i, iid in enumerate(self.m_tree.get_children(), 1):
            self.m_tree.set(iid, "no", i)

    def _m_move(self, delta):
        sel = list(self.m_tree.selection())
        if not sel:
            return
        children = list(self.m_tree.get_children())
        order = sorted(sel, key=children.index, reverse=(delta > 0))
        for iid in order:
            idx = self.m_tree.index(iid)
            new = idx + delta
            if 0 <= new < len(children):
                self.m_tree.move(iid, "", new)
        self._m_renumber()

    def _m_move_edge(self, top: bool):
        sel = list(self.m_tree.selection())
        if not sel:
            return
        children = list(self.m_tree.get_children())
        sel.sort(key=children.index)
        if top:
            for i, iid in enumerate(sel):
                self.m_tree.move(iid, "", i)
        else:
            for iid in sel:
                self.m_tree.move(iid, "", "end")
        self._m_renumber()

    def _m_sort(self):
        items = list(self.m_tree.get_children())
        items.sort(key=lambda iid: core._natural_key(self.m_tree.set(iid, "name")))
        for i, iid in enumerate(items):
            self.m_tree.move(iid, "", i)
        self._m_renumber()

    def _m_remove(self):
        for iid in self.m_tree.selection():
            self.m_tree.delete(iid)
        self._m_renumber()

    def _m_clear(self):
        self.m_tree.delete(*self.m_tree.get_children())

    def _m_edit_range_selected(self):
        sel = self.m_tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "범위를 지정할 파일을 먼저 선택하세요.")
            return
        self._m_open_range_editor(sel[0])

    def _m_edit_range(self, event):
        iid = self.m_tree.identify_row(event.y)
        if iid:
            self._m_open_range_editor(iid)

    def _m_open_range_editor(self, iid):
        self.m_tree.see(iid)
        bbox = self.m_tree.bbox(iid, "range")
        if not bbox:
            return
        x, y, w, h = bbox
        var = tk.StringVar(value=self.m_tree.set(iid, "range"))
        ent = ttk.Entry(self.m_tree, textvariable=var)
        ent.place(x=x, y=y, width=max(w, 140), height=h)
        ent.focus_set()
        ent.select_range(0, "end")

        def commit(_e=None):
            val = var.get().strip()
            pages = self.m_tree.set(iid, "pages")
            if val and pages.isdigit():
                try:
                    core.parse_ranges(val, int(pages))
                except ValueError as err:
                    messagebox.showwarning(APP_TITLE, str(err))
                    ent.focus_set()
                    return
            self.m_tree.set(iid, "range", val)
            ent.destroy()

        ent.bind("<Return>", commit)
        ent.bind("<FocusOut>", commit)
        ent.bind("<Escape>", lambda e: ent.destroy())

    def _m_browse_output(self):
        cur = Path(self.m_output.get()) if self.m_output.get() else None
        f = filedialog.asksaveasfilename(
            title="저장할 파일 이름",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialdir=str(cur.parent) if cur else None,
            initialfile=cur.name if cur else "합친파일.pdf",
        )
        if f:
            self.m_output.set(f)

    def _m_run(self):
        items = [(self.m_tree.set(i, "path"), self.m_tree.set(i, "range"))
                 for i in self.m_tree.get_children()]
        if not items:
            messagebox.showinfo(APP_TITLE, "합칠 PDF를 추가하세요.")
            return
        out = self.m_output.get().strip()
        if not out:
            messagebox.showinfo(APP_TITLE, "저장할 파일 경로를 지정하세요.")
            return
        if not out.lower().endswith(".pdf"):
            out += ".pdf"
            self.m_output.set(out)
        out_norm = os.path.normcase(os.path.abspath(out))
        if any(os.path.normcase(os.path.abspath(p)) == out_norm for p, _ in items):
            messagebox.showwarning(APP_TITLE, "저장 파일이 합칠 원본 파일과 같습니다. 다른 이름을 지정하세요.")
            return
        if os.path.exists(out) and not messagebox.askyesno(APP_TITLE, f"이미 있는 파일입니다. 덮어쓸까요?\n{out}"):
            return
        bookmark = self.m_bookmark.get()

        def job():
            self.log(f"합치기 시작: {len(items)}개 파일")
            result = core.merge_pdfs(
                items, out, add_bookmarks=bookmark, log=self.log,
                progress=lambda d, t: self.msg_q.put(("progress", (d, t))),
            )
            self.msg_q.put(("done", ("합치기 완료", f"저장됨:\n{result}", str(Path(result).parent))))

        self._run_bg(job)

    # ================================================================ 나누기 탭
    def _build_split_tab(self):
        t = self.split_tab
        hint = "나눌 PDF를 아래 목록에 끌어다 놓거나 [파일 추가]/[폴더 추가]를 누르세요. 여러 파일을 한 번에 나눌 수 있습니다."
        ttk.Label(t, text=hint, foreground="#555", wraplength=900).pack(anchor="w", pady=(0, PAD))

        mid = ttk.Frame(t)
        mid.pack(fill="both", expand=True)
        tree_frame, self.s_tree = self._make_tree(
            mid,
            ("name", "pages", "path"),
            ("파일명", "쪽수", "경로"),
            (260, 70, 480),
            ("w", "center", "w"),
        )
        for key in ("<Delete>", "<BackSpace>"):  # 맥의 delete 키는 BackSpace
            self.s_tree.bind(key, lambda e: self._s_remove())
        self._register_drop(self.s_tree, self._s_add_paths)
        self._register_drop(t, self._s_add_paths)

        btns = ttk.Frame(mid, padding=(PAD, 0, 0, 0))
        btns.pack(side="right", fill="y")
        tree_frame.pack(side="left", fill="both", expand=True)
        for text, cmd in (
            ("파일 추가", self._s_add_files),
            ("폴더 추가", self._s_add_folder),
            (None, None),
            ("선택 삭제", self._s_remove),
            ("모두 지우기", lambda: self.s_tree.delete(*self.s_tree.get_children())),
        ):
            if text is None:
                ttk.Separator(btns).pack(fill="x", pady=PAD)
            else:
                ttk.Button(btns, text=text, command=cmd, width=14).pack(fill="x", pady=1)

        # 분할 방식
        mode = ttk.LabelFrame(t, text="나누는 방식", padding=PAD)
        mode.pack(fill="x", pady=(PAD, 0))
        self.s_mode = tk.StringVar(value=core.SPLIT_EACH)
        self.s_every = tk.IntVar(value=2)
        self.s_ranges = tk.StringVar()
        ttk.Radiobutton(mode, text="한 쪽씩 (페이지마다 파일 1개)", value=core.SPLIT_EACH,
                        variable=self.s_mode).grid(row=0, column=0, sticky="w")
        r1 = ttk.Frame(mode)
        r1.grid(row=1, column=0, sticky="w", pady=2)
        ttk.Radiobutton(r1, text="", value=core.SPLIT_EVERY, variable=self.s_mode).pack(side="left")
        ttk.Spinbox(r1, from_=1, to=9999, width=6, textvariable=self.s_every,
                    command=lambda: self.s_mode.set(core.SPLIT_EVERY)).pack(side="left")
        ttk.Label(r1, text="쪽씩 묶어서 나누기").pack(side="left", padx=(4, 0))
        r2 = ttk.Frame(mode)
        r2.grid(row=2, column=0, sticky="ew", pady=2)
        mode.columnconfigure(0, weight=1)
        ttk.Radiobutton(r2, text="범위 지정:", value=core.SPLIT_RANGES, variable=self.s_mode).pack(side="left")
        ent = ttk.Entry(r2, textvariable=self.s_ranges, width=40)
        ent.pack(side="left", padx=(4, 0))
        ent.bind("<FocusIn>", lambda e: self.s_mode.set(core.SPLIT_RANGES))
        ttk.Label(r2, text="예: 1-3, 4-7, 8-   (쉼표마다 파일 1개, '8-'은 8쪽~끝)",
                  foreground="#555").pack(side="left", padx=(PAD, 0))

        # 저장 설정
        out = ttk.LabelFrame(t, text="저장 설정", padding=PAD)
        out.pack(fill="x", pady=(PAD, 0))
        out.columnconfigure(1, weight=1)
        self.s_out_mode = tk.StringVar(value="sub")
        self.s_out_dir = tk.StringVar()
        ttk.Radiobutton(out, text="원본 폴더 안에 '파일명_분할' 폴더를 만들어 저장", value="sub",
                        variable=self.s_out_mode).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(out, text="지정 폴더:", value="custom",
                        variable=self.s_out_mode).grid(row=1, column=0, sticky="w")
        dir_ent = ttk.Entry(out, textvariable=self.s_out_dir)
        dir_ent.grid(row=1, column=1, sticky="ew", padx=(4, 0))
        dir_ent.bind("<FocusIn>", lambda e: self.s_out_mode.set("custom"))
        self._register_drop(dir_ent, self._s_drop_out_dir)
        ttk.Button(out, text="찾아보기", command=self._s_browse_dir).grid(row=1, column=2, padx=(PAD, 0))

        ttk.Label(out, text="파일명 규칙:").grid(row=2, column=0, sticky="w", pady=(PAD, 0))
        self.s_pattern = tk.StringVar(value="{name}_p{pages}")
        ttk.Entry(out, textvariable=self.s_pattern).grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=(PAD, 0))
        ttk.Label(out, text="{name}=원본이름  {part}=순번  {pages}=쪽(3 또는 3-5)  {start}/{end}=시작/끝쪽",
                  foreground="#555").grid(row=3, column=1, sticky="w", padx=(4, 0))
        self.s_overwrite = tk.BooleanVar(value=False)
        ttk.Checkbutton(out, text="같은 이름 파일이 있으면 덮어쓰기 (끄면 '이름 (1).pdf'로 저장)",
                        variable=self.s_overwrite).grid(row=4, column=0, columnspan=3, sticky="w", pady=(PAD, 0))

        self.split_btn = ttk.Button(t, text="PDF 나누기", style="Accent.TButton", command=self._s_run)
        for w in (mid, mode, out):
            w.pack_forget()
        self.split_btn.pack(side="bottom", anchor="e", pady=(PAD, 0))
        out.pack(side="bottom", fill="x", pady=(PAD, 0))
        mode.pack(side="bottom", fill="x", pady=(PAD, 0))
        mid.pack(side="top", fill="both", expand=True)

    def _s_add_paths(self, paths):
        files = core.collect_pdfs(paths, recursive=self.m_recursive.get())
        existing = {os.path.normcase(self.s_tree.set(i, "path")) for i in self.s_tree.get_children()}
        added = 0
        for f in files:
            if os.path.normcase(f) in existing:
                continue
            self.s_tree.insert("", "end", values=(Path(f).name, self._pages_text(f), f))
            added += 1
        self.log(f"나누기 목록에 {added}개 추가" if added else "추가할 PDF가 없습니다.")

    def _s_add_files(self):
        files = filedialog.askopenfilenames(title="나눌 PDF 선택", filetypes=[("PDF", "*.pdf"), ("모든 파일", "*.*")])
        if files:
            self._s_add_paths(files)

    def _s_add_folder(self):
        d = filedialog.askdirectory(title="PDF가 있는 폴더 선택")
        if d:
            self._s_add_paths([d])

    def _s_remove(self):
        for iid in self.s_tree.selection():
            self.s_tree.delete(iid)

    def _s_browse_dir(self):
        d = filedialog.askdirectory(title="저장할 폴더 선택")
        if d:
            self.s_out_dir.set(d)
            self.s_out_mode.set("custom")

    def _s_drop_out_dir(self, paths):
        for p in paths:
            p = Path(p)
            d = p if p.is_dir() else p.parent
            self.s_out_dir.set(str(d))
            self.s_out_mode.set("custom")
            return

    def _s_run(self):
        files = [self.s_tree.set(i, "path") for i in self.s_tree.get_children()]
        if not files:
            messagebox.showinfo(APP_TITLE, "나눌 PDF를 추가하세요.")
            return
        mode = self.s_mode.get()
        try:
            every = int(self.s_every.get())
        except (tk.TclError, ValueError):
            messagebox.showwarning(APP_TITLE, "묶을 쪽수는 숫자로 입력하세요.")
            return
        ranges = self.s_ranges.get()
        if mode == core.SPLIT_RANGES and not ranges.strip():
            messagebox.showwarning(APP_TITLE, "나눌 페이지 범위를 입력하세요. 예: 1-3, 4-7, 8-")
            return
        out_mode = self.s_out_mode.get()
        custom_dir = self.s_out_dir.get().strip()
        if out_mode == "custom" and not custom_dir:
            messagebox.showwarning(APP_TITLE, "저장할 폴더를 지정하세요.")
            return
        pattern = self.s_pattern.get().strip() or "{name}_p{pages}"
        try:
            pattern.format(name="a", part="01", pages="1", start=1, end=1)
        except (KeyError, IndexError, ValueError) as e:
            messagebox.showwarning(APP_TITLE, f"파일명 규칙에 쓸 수 없는 항목이 있습니다: {e}")
            return
        overwrite = self.s_overwrite.get()

        def job():
            total_created = 0
            last_dir = ""
            for idx, f in enumerate(files, 1):
                src = Path(f)
                out_dir = custom_dir if out_mode == "custom" else str(src.parent / f"{src.stem}_분할")
                try:
                    created = core.split_pdf(f, out_dir, mode=mode, every_n=every, ranges=ranges,
                                             name_pattern=pattern, overwrite=overwrite, log=self.log)
                    total_created += len(created)
                    last_dir = out_dir
                except Exception as e:  # 한 파일이 실패해도 나머지는 계속
                    self.log(f"실패: {src.name} - {e}")
                self.msg_q.put(("progress", (idx, len(files))))
            self.msg_q.put(("done", ("나누기 완료",
                                     f"{len(files)}개 PDF → {total_created}개 파일 생성",
                                     last_dir)))

        self._run_bg(job)

    # ================================================================ 변환 탭
    def _build_convert_tab(self):
        t = self.convert_tab
        hint = "변환할 PDF를 아래 목록에 끌어다 놓거나 [파일 추가]/[폴더 추가]를 누르세요. 여러 파일을 한 번에 변환할 수 있습니다."
        ttk.Label(t, text=hint, foreground="#555", wraplength=900).pack(anchor="w", pady=(0, PAD))

        mid = ttk.Frame(t)
        tree_frame, self.c_tree = self._make_tree(
            mid,
            ("name", "pages", "path"),
            ("파일명", "쪽수", "경로"),
            (260, 70, 480),
            ("w", "center", "w"),
        )
        for key in ("<Delete>", "<BackSpace>"):
            self.c_tree.bind(key, lambda e: self._c_remove())
        self._register_drop(self.c_tree, self._c_add_paths)
        self._register_drop(t, self._c_add_paths)

        btns = ttk.Frame(mid, padding=(PAD, 0, 0, 0))
        btns.pack(side="right", fill="y")
        tree_frame.pack(side="left", fill="both", expand=True)
        for text, cmd in (
            ("파일 추가", self._c_add_files),
            ("폴더 추가", self._c_add_folder),
            (None, None),
            ("선택 삭제", self._c_remove),
            ("모두 지우기", lambda: self.c_tree.delete(*self.c_tree.get_children())),
        ):
            if text is None:
                ttk.Separator(btns).pack(fill="x", pady=PAD)
            else:
                ttk.Button(btns, text=text, command=cmd, width=14).pack(fill="x", pady=1)

        # 변환 형식
        fmt = ttk.LabelFrame(t, text="변환 형식", padding=PAD)
        fmt.columnconfigure(0, weight=1)
        self.c_format = tk.StringVar(value="docx")
        self.c_text_path = tk.BooleanVar(value=True)
        self.c_ranges = tk.StringVar()
        ttk.Radiobutton(fmt, text="Word 문서 (.docx)  — PDF 하나당 Word 파일 1개", value="docx",
                        variable=self.c_format).grid(row=0, column=0, sticky="w")
        ttk.Label(fmt, text="     문서로 만든 PDF는 잘 바뀌지만 레이아웃이 일부 어긋날 수 있고, 스캔 PDF는 그림으로만 들어갑니다.",
                  foreground="#555").grid(row=1, column=0, sticky="w")
        ttk.Radiobutton(fmt, text="SVG 그림 (.svg)  — 페이지마다 SVG 파일 1개", value="svg",
                        variable=self.c_format).grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Checkbutton(fmt, text="글자를 윤곽선(도형)으로 변환 — 글꼴 없는 PC에서도 똑같이 보임 (끄면 글자 편집 가능)",
                        variable=self.c_text_path).grid(row=3, column=0, sticky="w", padx=(22, 0))
        r = ttk.Frame(fmt)
        r.grid(row=4, column=0, sticky="w", pady=(PAD, 0))
        ttk.Label(r, text="페이지 범위:").pack(side="left")
        ttk.Entry(r, textvariable=self.c_ranges, width=30).pack(side="left", padx=(4, 0))
        ttk.Label(r, text="비우면 전체.  예: 1-3, 5", foreground="#555").pack(side="left", padx=(PAD, 0))

        # 저장 설정
        out = ttk.LabelFrame(t, text="저장 설정", padding=PAD)
        out.columnconfigure(1, weight=1)
        self.c_out_mode = tk.StringVar(value="same")
        self.c_out_dir = tk.StringVar()
        ttk.Radiobutton(out, text="원본과 같은 폴더에 저장 (SVG는 '파일명_svg' 폴더를 만들어 저장)", value="same",
                        variable=self.c_out_mode).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(out, text="지정 폴더:", value="custom",
                        variable=self.c_out_mode).grid(row=1, column=0, sticky="w")
        dir_ent = ttk.Entry(out, textvariable=self.c_out_dir)
        dir_ent.grid(row=1, column=1, sticky="ew", padx=(4, 0))
        dir_ent.bind("<FocusIn>", lambda e: self.c_out_mode.set("custom"))
        self._register_drop(dir_ent, self._c_drop_out_dir)
        ttk.Button(out, text="찾아보기", command=self._c_browse_dir).grid(row=1, column=2, padx=(PAD, 0))
        self.c_overwrite = tk.BooleanVar(value=False)
        ttk.Checkbutton(out, text="같은 이름 파일이 있으면 덮어쓰기 (끄면 '이름 (1)'로 저장)",
                        variable=self.c_overwrite).grid(row=2, column=0, columnspan=3, sticky="w", pady=(PAD, 0))

        self.convert_btn = ttk.Button(t, text="변환하기", style="Accent.TButton", command=self._c_run)
        self.convert_btn.pack(side="bottom", anchor="e", pady=(PAD, 0))
        out.pack(side="bottom", fill="x", pady=(PAD, 0))
        fmt.pack(side="bottom", fill="x", pady=(PAD, 0))
        mid.pack(side="top", fill="both", expand=True)

        missing = core.conversion_missing()
        if missing:
            self.log("※ 변환 기능에 필요한 패키지가 없습니다: " + ", ".join(missing)
                     + "  →  'pip install -r requirements.txt' 후 다시 실행하세요.")

    def _c_add_paths(self, paths):
        files = core.collect_pdfs(paths, recursive=self.m_recursive.get())
        existing = {os.path.normcase(self.c_tree.set(i, "path")) for i in self.c_tree.get_children()}
        added = 0
        for f in files:
            if os.path.normcase(f) in existing:
                continue
            self.c_tree.insert("", "end", values=(Path(f).name, self._pages_text(f), f))
            added += 1
        self.log(f"변환 목록에 {added}개 추가" if added else "추가할 PDF가 없습니다.")

    def _c_add_files(self):
        files = filedialog.askopenfilenames(title="변환할 PDF 선택", filetypes=[("PDF", "*.pdf"), ("모든 파일", "*.*")])
        if files:
            self._c_add_paths(files)

    def _c_add_folder(self):
        d = filedialog.askdirectory(title="PDF가 있는 폴더 선택")
        if d:
            self._c_add_paths([d])

    def _c_remove(self):
        for iid in self.c_tree.selection():
            self.c_tree.delete(iid)

    def _c_browse_dir(self):
        d = filedialog.askdirectory(title="저장할 폴더 선택")
        if d:
            self.c_out_dir.set(d)
            self.c_out_mode.set("custom")

    def _c_drop_out_dir(self, paths):
        for p in paths:
            p = Path(p)
            self.c_out_dir.set(str(p if p.is_dir() else p.parent))
            self.c_out_mode.set("custom")
            return

    def _c_run(self):
        missing = core.conversion_missing()
        if missing:
            messagebox.showerror(APP_TITLE, "변환에 필요한 패키지가 설치되지 않았습니다: " + ", ".join(missing)
                                 + "\n\n명령 창에서 'pip install -r requirements.txt'를 실행한 뒤 다시 시도하세요.")
            return
        files = [self.c_tree.set(i, "path") for i in self.c_tree.get_children()]
        if not files:
            messagebox.showinfo(APP_TITLE, "변환할 PDF를 추가하세요.")
            return
        fmt = self.c_format.get()
        ranges = self.c_ranges.get()
        if ranges.strip():
            for i in self.c_tree.get_children():
                pages = self.c_tree.set(i, "pages")
                if pages.isdigit():
                    try:
                        core.parse_ranges(ranges, int(pages))
                    except ValueError as e:
                        messagebox.showwarning(APP_TITLE, f"{self.c_tree.set(i, 'name')}: {e}")
                        return
        out_mode = self.c_out_mode.get()
        custom_dir = self.c_out_dir.get().strip()
        if out_mode == "custom" and not custom_dir:
            messagebox.showwarning(APP_TITLE, "저장할 폴더를 지정하세요.")
            return
        text_as_path = self.c_text_path.get()
        overwrite = self.c_overwrite.get()

        def job():
            ok = 0
            last_dir = ""
            self.log(f"변환 시작: {len(files)}개 파일 → {'Word' if fmt == 'docx' else 'SVG'}")
            for idx, f in enumerate(files, 1):
                src = Path(f)
                base = Path(custom_dir) if out_mode == "custom" else src.parent
                try:
                    if fmt == "docx":
                        target = core.unique_path(base / f"{src.stem}.docx", overwrite)
                        core.convert_to_docx(f, str(target), ranges=ranges, log=self.log)
                        last_dir = str(target.parent)
                    else:
                        out_dir = base / f"{src.stem}_svg" if out_mode == "same" else base
                        core.convert_to_svg(f, str(out_dir), ranges=ranges, text_as_path=text_as_path,
                                            overwrite=overwrite, log=self.log)
                        last_dir = str(out_dir)
                    ok += 1
                except Exception as e:  # 한 파일이 실패해도 나머지는 계속
                    self.log(f"실패: {src.name} - {e}")
                self.msg_q.put(("progress", (idx, len(files))))
            self.msg_q.put(("done", ("변환 완료", f"{len(files)}개 중 {ok}개 변환 성공", last_dir)))

        self._run_bg(job)


def main():
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # 고해상도 화면에서 흐릿함 방지
        except Exception:
            pass
    root = TkinterDnD.Tk() if DND_OK else tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
