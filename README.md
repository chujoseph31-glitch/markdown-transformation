# Markdown → Word / PDF 无损转换器

将 Markdown **全格式**（标题、表格、引用、代码块、加粗/斜体/删除线、列表、链接、图片、emoji、中文）转换为 `.docx` 和 `.pdf`，保证格式不丢失。

自带 **图形界面（GUI）** 与 **命令行** 两种用法，可打包为独立 exe 分发。

## 方案（保真度最优）

| 输出 | 链路 | 为什么最优 |
|---|---|---|
| **Word (.docx)** | `pandoc` 直接转换 | pandoc 是业界标准，md → docx **原生映射为 Word 真实样式**（Heading 1/2/3、Table Grid、Block Quotation、Code Block…），而非图片或伪格式 |
| **PDF** | `pandoc` → 自包含 HTML（内嵌打印级 CSS）→ 无头 Chrome `--print-to-pdf` | Chrome 像素级还原中文 / 表格 / emoji / 代码块 / 图片；免装 ~1GB 的 LaTeX 引擎 |

## 文件结构

```
markdown-transformation/
├── app.py                  # 图形界面（CustomTkinter）：拖拽、批处理、进度、日志
├── converter.py            # 核心引擎（CLI / GUI / exe 共用）
├── markdown_transformer.py # 命令行版
├── build.bat               # 一键打包独立 exe
└── icon.ico                # 应用图标
```

## 一、图形界面（推荐）

```powershell
python app.py
```

功能：
- **拖拽 .md 文件**到窗口即加入队列（也支持「添加文件 / 添加目录」批量添加）
- 可选输出目录；勾选生成 Word / PDF / 二者
- 后台线程转换，界面不卡顿；实时进度条 + 日志
- 深色 / 浅色 / 跟随系统 主题切换
- 「打开输出目录」直达产物

## 二、命令行

```powershell
python markdown_transformer.py 文档.md                        # 单文件 → docx + pdf
python markdown_transformer.py 目录\                          # 批处理目录下所有 *.md
python markdown_transformer.py 文档.md --outdir 输出\          # 指定输出目录
python markdown_transformer.py 文档.md --docx-only|--pdf-only # 只转一种
python markdown_transformer.py 文档.md --open                 # 完成后自动打开
```

## 三、打包独立 exe

```powershell
# 一键打包（自动定位 pandoc，产物内置 pandoc，可在未装 pandoc 的电脑上运行）
build.bat

# 或手动指定 pandoc 路径
build.bat "C:\path\to\pandoc.exe"
```

产物：`dist\MarkdownConverter.exe`（单文件，约 200 MB，含 pandoc 引擎）。
- PDF 渲染使用目标电脑上的 **Chrome / Edge**（Windows 10/11 自带 Edge，无需额外安装）。
- 用 `--windowed` 打包，无黑窗，双击即用。

## 四、安装依赖（源码运行）

```powershell
winget install --id JohnMacFarlane.Pandoc -e --accept-source-agreements --accept-package-agreements
python -m pip install -i https://pypi.org/simple customtkinter tkinterdnd2 pyinstaller
```

## 已验证

示例文件 `13_FSCN1_fibrosis.md` 实测：
- **DOCX**：1×Heading1、4×Heading2、12×Heading3、8 张表格全部映射为原生 Word 样式，删除线（~~…~~）保留；
- **PDF**：10 页，中文字体（Microsoft YaHei）与西文字体（Segoe UI）正确嵌入，全部章节 / 表格 / emoji 内容完整。
