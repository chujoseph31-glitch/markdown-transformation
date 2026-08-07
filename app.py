#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown → Word/PDF 转换器 —— 图形界面（CustomTkinter）。

特性：
  * 支持拖拽 .md 文件 / 添加文件 / 添加目录（批处理）
  * 输出目录自选、格式勾选（Word / PDF / 二者）
  * 实时进度条 + 日志；转换在后台线程执行，界面不卡顿
  * 深色 / 浅色 / 跟随系统 外观切换
  * 打包为 exe 时自动定位内置 pandoc（见 converter.py）

启动：python app.py    打包：见 build.bat / README。
"""

import os
import queue
import threading
from pathlib import Path

import customtkinter as ctk
from tkinter import filedialog, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD

from converter import convert_batch, engine_info

APP_NAME = "Markdown → Word/PDF 转换器"
APP_VERSION = "1.0.0"

ctk.set_appearance_mode("system")          # 跟随系统深/浅色
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("680x720")
        self.minsize(600, 640)

        self.files: dict[str, Path] = {}   # resolved 路径 → 源文件
        self.running = False
        self.outdir_default: Path | None = None
        self._dnd_ok = False
        self._msg_queue: queue.Queue = queue.Queue()  # 工作线程 → 主线程消息

        self._setup_dnd()
        self._build_ui()
        self.after(80, self._poll_queue)     # 主线程轮询消息队列
        self.after(120, self._report_engine)

    # ------------------------------------------------------------ 拖拽支持 --
    def _setup_dnd(self) -> None:
        """把整个窗口注册为 .md 文件拖放目标（失败则静默降级为按钮选择）。"""
        try:
            TkinterDnD._require(self)      # 加载 tkdnd 库到 Tcl 解释器
            self.tk.call("tkdnd::drop_target", "register", self._w, DND_FILES)
            self.bind("<<Drop>>", self._on_drop)
            self._dnd_ok = True
        except Exception:                  # noqa: BLE001
            self._dnd_ok = False

    def _on_drop(self, event) -> None:
        try:
            paths = self.tk.splitlist(event.data)  # 正确处理含空格路径
        except Exception:                  # noqa: BLE001
            paths = [event.data]
        for p in paths:
            self._add_path(p)

    # ------------------------------------------------------------ 界面构建 --
    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)   # 文件区占主要空间

        # --- 顶部标题 + 外观切换 ---
        top = ctk.CTkFrame(self, corner_radius=0)
        top.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            top, text=APP_NAME,
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=(16, 8), pady=10, sticky="w")
        self.opt_theme = ctk.CTkOptionMenu(
            top, values=["跟随系统", "浅色", "深色"], width=110,
            command=self._on_theme,
        )
        self.opt_theme.set("跟随系统")
        self.opt_theme.grid(row=0, column=1, padx=(8, 16), pady=10)
        ctk.CTkLabel(
            top, text=f"v{APP_VERSION}", text_color="gray",
            font=ctk.CTkFont(size=11),
        ).grid(row=1, column=1, padx=(8, 16), sticky="e")

        # --- 文件区 ---
        body = ctk.CTkFrame(self)
        body.grid(row=1, column=0, sticky="nsew", padx=12, pady=(10, 6))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        hint = "将 .md 文件拖到窗口中，或点击下方按钮添加" if self._dnd_ok else "点击下方按钮添加 .md 文件"
        ctk.CTkLabel(body, text=f"📄 待转换文件（{hint}）", anchor="w").grid(
            row=0, column=0, sticky="ew", padx=12, pady=(10, 4))

        self.file_frame = ctk.CTkScrollableFrame(body, label_text="")
        self.file_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=0)
        self.file_frame.grid_columnconfigure(0, weight=1)

        btns = ctk.CTkFrame(body, fg_color="transparent")
        btns.grid(row=2, column=0, sticky="ew", padx=12, pady=8)
        for i in range(4):
            btns.grid_columnconfigure(i, weight=1)
        ctk.CTkButton(btns, text="添加文件…", command=self._pick_files).grid(row=0, column=0, padx=4)
        ctk.CTkButton(btns, text="添加目录…", command=self._pick_dir).grid(row=0, column=1, padx=4)
        ctk.CTkButton(btns, text="清空列表", fg_color="gray", hover_color="#666",
                      command=self._clear_files).grid(row=0, column=2, padx=4)

        # --- 输出设置 ---
        opt = ctk.CTkFrame(self)
        opt.grid(row=2, column=0, sticky="nsew", padx=12, pady=6)
        opt.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(opt, text="📂 输出目录", anchor="w").grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 2))
        row0 = ctk.CTkFrame(opt, fg_color="transparent")
        row0.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 4))
        row0.grid_columnconfigure(0, weight=1)
        self.ent_outdir = ctk.CTkEntry(row0, placeholder_text="留空 = 输出到各源文件同目录")
        self.ent_outdir.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(row0, text="浏览…", width=90, command=self._pick_outdir).grid(row=0, column=1)

        row1 = ctk.CTkFrame(opt, fg_color="transparent")
        row1.grid(row=2, column=0, sticky="ew", padx=12, pady=(4, 10))
        row1.grid_columnconfigure(0, weight=1)
        self.cb_docx = ctk.CTkCheckBox(row1, text="生成 Word (.docx)", width=170)
        self.cb_docx.select()
        self.cb_docx.grid(row=0, column=0, sticky="w")
        self.cb_pdf = ctk.CTkCheckBox(row1, text="生成 PDF", width=120)
        self.cb_pdf.select()
        self.cb_pdf.grid(row=0, column=1, sticky="w")

        # --- 操作 + 进度 ---
        act = ctk.CTkFrame(self)
        act.grid(row=3, column=0, sticky="ew", padx=12, pady=(6, 4))
        act.grid_columnconfigure(0, weight=1)
        self.btn_start = ctk.CTkButton(
            act, text="▶ 开始转换", height=42, font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start,
        )
        self.btn_start.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.btn_open = ctk.CTkButton(
            act, text="打开输出目录", fg_color="gray", hover_color="#666",
            command=self._open_outdir,
        )
        self.btn_open.grid(row=0, column=1, padx=(8, 0))

        self.progress = ctk.CTkProgressBar(self)
        self.progress.grid(row=4, column=0, sticky="ew", padx=12, pady=(2, 0))
        self.progress.set(0)
        self.lbl_status = ctk.CTkLabel(self, text="就绪", anchor="w", text_color="gray")
        self.lbl_status.grid(row=5, column=0, sticky="ew", padx=14, pady=2)

        # --- 日志 ---
        ctk.CTkLabel(self, text="日志", anchor="w").grid(
            row=6, column=0, sticky="ew", padx=14, pady=(6, 0))
        self.log = ctk.CTkTextbox(self, height=170, wrap="word", state="disabled")
        self.log.grid(row=7, column=0, sticky="ew", padx=12, pady=(0, 12))

    # ------------------------------------------------------------ 事件回调 --
    def _on_theme(self, mode: str) -> None:
        mapping = {"跟随系统": "system", "浅色": "light", "深色": "dark"}
        ctk.set_appearance_mode(mapping[mode])

    def _add_path(self, raw: str) -> None:
        p = Path(raw).resolve()
        if not p.exists():
            self._log(f"忽略不存在的路径：{raw}")
            return
        if p.suffix.lower() != ".md":
            self._log(f"忽略非 .md 文件：{p.name}")
            return
        key = str(p)
        if key in self.files:
            return
        self.files[key] = p
        if self.outdir_default is None and self.ent_outdir.get().strip() == "":
            self.outdir_default = p.parent
            self.ent_outdir.insert(0, str(p.parent))
        self._render_file_row(p)

    def _render_file_row(self, p: Path) -> None:
        row = ctk.CTkFrame(self.file_frame, fg_color="transparent")
        row.grid_columnconfigure(0, weight=1)
        row.grid(sticky="ew", padx=2, pady=1)
        label = ctk.CTkLabel(
            row, text=str(p), anchor="w", wraplength=430,
            font=ctk.CTkFont(size=13),
        )
        label.grid(row=0, column=0, sticky="ew", padx=(4, 4))
        ctk.CTkButton(
            row, text="✕", width=26, height=24, fg_color="transparent",
            hover_color="#e33", text_color="gray",
            command=lambda key=str(p): self._remove_file(key),
        ).grid(row=0, column=1, padx=(2, 4))

    def _remove_file(self, key: str) -> None:
        self.files.pop(key, None)
        self._rebuild_list()

    def _rebuild_list(self) -> None:
        for child in self.file_frame.winfo_children():
            child.destroy()
        for key in self.files:
            self._render_file_row(self.files[key])

    def _clear_files(self) -> None:
        self.files.clear()
        self._rebuild_list()

    def _pick_files(self) -> None:
        raw = filedialog.askopenfilenames(
            title="选择 Markdown 文件",
            filetypes=[("Markdown", "*.md *.markdown"), ("所有文件", "*.*")],
        )
        for f in raw:
            self._add_path(f)

    def _pick_dir(self) -> None:
        d = filedialog.askdirectory(title="选择包含 .md 文件的目录")
        if d:
            p = Path(d)
            for f in sorted(p.glob("*.md")):
                self._add_path(str(f))

    def _pick_outdir(self) -> None:
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.ent_outdir.delete(0, "end")
            self.ent_outdir.insert(0, d)

    def _open_outdir(self) -> None:
        text = self.ent_outdir.get().strip()
        target = Path(text).resolve() if text else (self.outdir_default or Path.cwd())
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(target)  # noqa: S606

    # ------------------------------------------------------------ 转换控制 --
    def _start(self) -> None:
        if self.running:
            return
        if not self.files:
            self._log("请先添加要转换的 .md 文件。")
            return
        do_docx = bool(self.cb_docx.get())
        do_pdf = bool(self.cb_pdf.get())
        if not (do_docx or do_pdf):
            self._log("请至少勾选一种输出格式（Word 或 PDF）。")
            return
        outdir = Path(self.ent_outdir.get().strip()) if self.ent_outdir.get().strip() else None
        files = list(self.files.values())
        self.running = True
        self.btn_start.configure(state="disabled", text="转换中…")
        self.progress.set(0)
        self._log(f"▶ 开始转换 {len(files)} 个文件，输出目录：{outdir or '各源文件同目录'}")
        threading.Thread(
            target=self._worker, args=(files, outdir, do_docx, do_pdf), daemon=True,
        ).start()

    def _worker(self, files, outdir, do_docx, do_pdf) -> None:
        # 工作线程不触碰任何 Tk 对象，仅向线程安全队列投递消息，
        # 由主线程 _poll_queue 轮询后更新界面。
        try:
            made, failed = convert_batch(
                files,
                outdir=outdir,
                do_docx=do_docx,
                do_pdf=do_pdf,
                on_progress=lambda d, t, m: self._msg_queue.put(("progress", d, t, m)),
                on_log=lambda line: self._msg_queue.put(("log", line)),
            )
            self._msg_queue.put(("done", made, failed, None))
        except Exception as e:  # noqa: BLE001
            self._msg_queue.put(("done", [], [], str(e)))

    def _poll_queue(self) -> None:
        """主线程轮询消息队列，更新进度条 / 日志 / 完成状态。"""
        try:
            while True:
                kind, *rest = self._msg_queue.get_nowait()
                if kind == "progress":
                    done, total, text = rest
                    self.progress.set(done / total if total else 0)
                    self.lbl_status.configure(text=f"正在处理：{text}   [{done}/{total}]")
                elif kind == "log":
                    self._log(rest[0])
                elif kind == "done":
                    self._finish(rest[0], rest[1], rest[2])
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def _finish(self, made, failed, fatal: str | None = None) -> None:
        self.running = False
        self.btn_start.configure(state="normal", text="▶ 开始转换")
        if fatal:
            self.progress.set(0)
            self.lbl_status.configure(text="出错")
            self._log(f"✗ {fatal}")
            messagebox.showerror(APP_NAME, fatal)
            return
        self.lbl_status.configure(
            text=f"完成：成功 {len(made)} 个" + (f"，失败 {len(failed)} 个" if failed else ""))
        self.progress.set(1.0)
        self._log(f"✅ 转换完成：生成 {len(made)} 个文件，失败 {len(failed)} 个")
        if failed:
            self._log("失败文件：" + "，".join(failed))
        if made and not failed:
            messagebox.showinfo(APP_NAME, f"转换完成，共生成 {len(made)} 个文件。")

    # ------------------------------------------------------------ 辅助输出 --
    def _log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _report_engine(self) -> None:
        info = engine_info()
        self._log(f"转换引擎：pandoc = {info['pandoc'] or '（未找到！）'}")
        self._log(f"PDF 渲染：chrome = {info['chrome'] or '（未找到，无法生成 PDF）'}")
        if not info["pandoc"]:
            messagebox.showwarning(
                APP_NAME,
                "未找到 pandoc 转换引擎。\n\n请安装后重新打开本软件：\n"
                "  winget install --id JohnMacFarlane.Pandoc -e\n"
                "（打包版已内置 pandoc，无需安装）",
            )
        elif not info["chrome"]:
            messagebox.showwarning(
                APP_NAME, "未找到 Chrome / Edge，PDF 生成不可用，但仍可转换 Word。"
            )


if __name__ == "__main__":
    app = App()
    app.mainloop()
