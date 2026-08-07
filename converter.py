#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown → Word / PDF 转换引擎（CLI 与 GUI 共用）。

两条业界标准链路，保真度最大化：
  * Word : pandoc           —— md → docx 原生映射为 Word 真实样式（Heading/Table Grid 等）
  * PDF  : pandoc → HTML（内嵌打印级 CSS）→ 无头 Chrome --print-to-pdf，像素级还原

打包成 exe 时：pandoc.exe 通过 PyInstaller --add-binary 内置在 exe 中，
运行时从 sys._MEIPASS 自动定位（find_pandoc）。Chrome/Edge 使用系统已装版本。
"""

import glob
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

__all__ = [
    "find_pandoc",
    "find_chrome",
    "engine_info",
    "convert_batch",
    "build_css",
]


class ConverterError(Exception):
    """转换过程中的可预期错误（工具缺失 / 转换失败等）。"""


# ---------------------------------------------------------------- 工具发现 --

def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", "")) if _is_frozen() else Path("")


def find_pandoc() -> str | None:
    """定位 pandoc：① 打包内置（_MEIPASS）→ ② PATH → ③ winget / Program Files。"""
    if _is_frozen():
        bundled = _bundle_dir() / "pandoc.exe"
        if bundled.exists():
            return str(bundled)
    exe = shutil.which("pandoc")
    if exe:
        return exe
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages",
        Path("C:/Program Files/Pandoc"),
    ]
    for root in roots:
        for cand in glob.glob(str(root / "**" / "pandoc.exe"), recursive=True):
            return cand
    return None


def find_chrome() -> str | None:
    """定位 Chrome / Edge（PDF 渲染）。"""
    exe = shutil.which("chrome") or shutil.which("chrome.exe")
    if exe:
        return exe
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for cand in candidates:
        if os.path.exists(cand):
            return cand
    return None


def engine_info() -> dict:
    """返回引擎就绪状态，供 GUI/CLI 启动时提示。"""
    return {
        "pandoc": find_pandoc(),
        "chrome": find_chrome(),
    }


# ----------------------------------------------------------------- 打印 CSS --

def build_css() -> str:
    """打印级样式：A4 + 边距 + 中文/emoji 字体回退 + 表格边框 + 代码块 + 分页控制。"""
    return r"""
@page { size: A4; margin: 2.2cm 2cm 2.4cm 2cm; }
* { box-sizing: border-box; }
html { font-size: 11pt; }
body {
  font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC",
               "Noto Sans CJK SC", "Source Han Sans SC", SimSun, sans-serif;
  line-height: 1.65; color: #1a1a1a; margin: 0;
}
h1,h2,h3,h4,h5,h6,p,li,td,th,blockquote,strong,em,del,span,div,dd,dt,figcaption {
  font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC",
               "Noto Sans CJK SC", SimSun,
               "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji", sans-serif;
}
h1 { font-size: 20pt; font-weight: 700; color: #1f3b57;
     border-bottom: 2px solid #2c5f8a; padding-bottom: 6px; margin: .8em 0 .5em; }
h2 { font-size: 16pt; font-weight: 700; color: #2c5f8a;
     border-left: 5px solid #2c5f8a; padding-left: 10px; margin: 1em 0 .5em; }
h3 { font-size: 13.5pt; font-weight: 700; color: #2c5f8a; margin: .9em 0 .4em; }
h4 { font-size: 12pt;  font-weight: 700; color: #2c5f8a; margin: .8em 0 .4em; }
h5 { font-size: 11pt;  font-weight: 700; margin: .7em 0 .3em; }
h6 { font-size: 10.5pt;font-weight: 700; color: #555; margin: .7em 0 .3em; }
h1,h2,h3,h4,h5,h6 { page-break-after: avoid; }
p { margin: .5em 0; word-wrap: break-word; overflow-wrap: break-word; }
a { color: #1a5f9e; text-decoration: underline; }
code { font-family: Consolas, "Courier New", monospace; font-size: .9em;
       background: #f5f5f5; border: 1px solid #e0e0e0; border-radius: 3px; padding: 1px 4px; }
pre  { background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 4px;
       padding: 10px 12px; white-space: pre-wrap; word-break: break-word;
       page-break-inside: avoid; }
pre code { background: none; border: none; padding: 0; font-size: 9pt; }
table { width: 100%; border-collapse: collapse; margin: .6em 0; font-size: 9.5pt; }
th, td { border: 1px solid #b8b8b8; padding: 5px 8px; text-align: left;
         vertical-align: top; line-height: 1.5; }
th { background: #eef3f8; font-weight: 600; }
tbody tr:nth-child(even) td { background: #f9fbfd; }
tr { page-break-inside: avoid; }
blockquote { margin: .8em 0; padding: 6px 14px; border-left: 4px solid #c8d6e5;
             background: #f7f9fb; color: #444; }
blockquote p { margin: .3em 0; }
ul, ol { margin: .4em 0; padding-left: 1.6em; }
li { margin: .2em 0; }
li > p { margin: .2em 0; }
input[type="checkbox"] { margin-right: 6px; }
hr { border: none; border-top: 1px solid #ccc; margin: 1.2em 0; }
img { max-width: 100%; height: auto; page-break-inside: avoid; }
table, pre, blockquote { page-break-inside: auto; }
dl { margin: .5em 0; }
dt { font-weight: 700; }
dd { margin: 0 0 .4em 1.6em; }
"""


# ---------------------------------------------------------------- 转换逻辑 --

def _run(cmd: list, on_log) -> None:
    if on_log:
        on_log("$ " + " ".join(str(c) for c in cmd))
    try:
        subprocess.run(cmd, check=True, timeout=300)
    except subprocess.CalledProcessError as e:
        raise ConverterError(f"命令执行失败（退出码 {e.returncode}）：{e}") from e
    except subprocess.TimeoutExpired as e:
        raise ConverterError("命令执行超时（>300s）") from e


def _to_docx(pandoc: str, md: Path, out: Path, on_log) -> None:
    """pandoc md → docx，原生 Word 样式。"""
    _run(
        [
            pandoc,
            str(md),
            "-o", str(out),
            "--resource-path=" + str(md.parent),
            "--standalone",
        ],
        on_log,
    )


def _to_pdf(pandoc: str, chrome: str, md: Path, out: Path, on_log) -> None:
    """pandoc → 自包含 HTML（内嵌 CSS/图片）→ 无头 Chrome 打印为 PDF。"""
    with tempfile.TemporaryDirectory(prefix="md2pdf_") as tmp:
        tmpdir = Path(tmp)
        css_file = tmpdir / "_style_header.html"
        css_file.write_text(f"<style>{build_css()}</style>", encoding="utf-8")
        html_file = tmpdir / (md.stem + ".html")

        _run(
            [
                pandoc,
                str(md),
                "--standalone",
                "--embed-resources",
                "-t", "html5",
                "-H", str(css_file),
                "--resource-path=" + str(md.parent),
                "-o", str(html_file),
            ],
            on_log,
        )
        _run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-pdf-header-footer",
                "--force-color-profile=srgb",
                "--virtual-time-budget=10000",
                f"--print-to-pdf={os.path.abspath(out)}",
                html_file.resolve().as_uri(),
            ],
            on_log,
        )


def convert_batch(
    files: list[Path],
    outdir: Path | None = None,
    do_docx: bool = True,
    do_pdf: bool = True,
    on_progress=None,
    on_log=None,
) -> tuple[list[Path], list[str]]:
    """批量转换一组 .md 文件。

    files      要转换的 markdown 文件路径
    outdir     输出目录（None = 与源文件同目录）
    do_docx    是否生成 .docx
    do_pdf     是否生成 .pdf
    on_progress(done, total, msg)  进度回调（每个输出生成后调用一次）
    on_log(line)                   日志回调（底层命令、错误详情）

    返回 (成功生成的文件列表, 失败的文件名列表)。
    """
    pandoc = find_pandoc()
    chrome = find_chrome()
    if not pandoc:
        raise ConverterError("未找到 pandoc 转换引擎，请先安装：winget install JohnMacFarlane.Pandoc")
    if do_pdf and not chrome:
        raise ConverterError("未找到 Chrome/Edge（用于渲染 PDF），请先安装 Chrome 或 Edge")

    dest = outdir or Path(files[0]).parent if files else Path(".")
    if outdir:
        outdir.mkdir(parents=True, exist_ok=True)

    formats = (1 if do_docx else 0) + (1 if do_pdf else 0)
    total = len(files) * formats
    done = 0
    made: list[Path] = []
    failed: list[str] = []

    for md in files:
        md = Path(md).resolve()
        try:
            if do_docx:
                out = Path(dest) / f"{md.stem}.docx"
                _to_docx(pandoc, md, out, on_log)
                made.append(out)
                done += 1
                if on_progress:
                    on_progress(done, total, f"{md.name} → docx")
            if do_pdf:
                out = Path(dest) / f"{md.stem}.pdf"
                _to_pdf(pandoc, chrome, md, out, on_log)
                made.append(out)
                done += 1
                if on_progress:
                    on_progress(done, total, f"{md.name} → pdf")
            if on_log:
                on_log(f"[OK] {md.name}  完成")
        except Exception as e:  # noqa: BLE001
            failed.append(md.name)
            if on_log:
                on_log(f"[失败] {md.name}：{e}")
    return made, failed
