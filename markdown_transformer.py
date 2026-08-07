#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown → Word (.docx) 与 PDF 转换器 —— 命令行版。

引擎实现见 converter.py（与 GUI 共用）。本文件只负责命令行入口与进度展示。

用法：
  python markdown_transformer.py <文件.md 或 目录> [选项]

选项：
  --outdir 目录        输出目录（默认与源文件同目录）
  --docx-only          仅转 Word
  --pdf-only           仅转 PDF
  --open               完成后用系统默认程序打开生成的文档
  --verbose            打印每条转换命令
"""

import argparse
import sys
from pathlib import Path

# Windows 控制台默认 GBK，强制 stdout/stderr 用 UTF-8，避免中文/符号/emoji 打印崩溃
for _stream in (sys.stdout, sys.stderr):
    if _stream and hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from converter import ConverterError, convert_batch, engine_info


def collect_inputs(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(p.glob("*.md")))
        else:
            files.append(p)
    if not files:
        sys.exit("错误：未找到任何 .md 文件。请指定文件或目录。")
    return files


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Markdown 无损转换 Word (.docx) 与 PDF",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    ap.add_argument("inputs", nargs="+", help="一个或多个 .md 文件，或目录（转换其中所有 *.md）")
    ap.add_argument("--outdir", default=None, help="输出目录（默认与源文件同目录）")
    ap.add_argument("--docx-only", action="store_true", help="仅转换 Word")
    ap.add_argument("--pdf-only", action="store_true", help="仅转换 PDF")
    ap.add_argument("--open", action="store_true", help="完成后用系统默认程序打开")
    ap.add_argument("--verbose", action="store_true", help="打印每条转换命令")
    args = ap.parse_args()

    info = engine_info()
    if not info["pandoc"]:
        sys.exit(
            "错误：未找到 pandoc。请先安装：\n"
            "  winget install --id JohnMacFarlane.Pandoc -e\n"
            "安装完成后重新运行本脚本。"
        )
    if not args.pdf_only and not info["chrome"]:
        sys.exit("错误：未找到 Chrome/Edge（用于渲染 PDF）。请先安装 Chrome。")

    do_docx = not args.pdf_only
    do_pdf = not args.docx_only

    print(f"引擎：pandoc = {info['pandoc']}")
    print(f"渲染：chrome = {info['chrome'] or '（无需，仅转 Word）'}\n")

    def on_log(line: str) -> None:
        if args.verbose or line.startswith("[") or "$" not in line:
            print(line)

    def on_progress(done: int, total: int, msg: str) -> None:
        print(f"  [{done}/{total}] {msg}")

    try:
        made, failed = convert_batch(
            collect_inputs(args.inputs),
            outdir=Path(args.outdir) if args.outdir else None,
            do_docx=do_docx,
            do_pdf=do_pdf,
            on_progress=on_progress,
            on_log=on_log,
        )
    except ConverterError as e:
        sys.exit(f"错误：{e}")

    print("\n=== 转换完成 ===")
    for f in made:
        size = f.stat().st_size / 1024 if f.exists() else 0
        print(f"  {f}  ({size:.0f} KB)")
    if failed:
        print(f"失败：{len(failed)} 个 → {', '.join(failed)}")
        sys.exit(1)

    if args.open:
        for f in made:
            os_startfile(f)


def os_startfile(f: Path) -> None:
    import os
    os.startfile(f)  # noqa: S606


if __name__ == "__main__":
    main()
