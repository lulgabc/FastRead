#!/usr/bin/env python3
"""Regenerate README.md and index.html from catalog.json.

Also refreshes the in-book library navigation (prev/next/index) via
tools/enhance_books.py, so adding a book only needs one command.

Options:
    --check       validate catalog.json + books/ consistency, then exit
    --skip-books  do not touch the tutorial HTML files
"""
import argparse
import json
from collections import Counter
import math
from html import escape as esc
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog_lib  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ROWS = catalog_lib.load_rows()
COVERS = {}
if (ROOT / "covers.json").exists():
    COVERS = {r["file"]: r for r in json.load(open(ROOT / "covers.json", encoding="utf-8"))}

PAPERS = []
if (ROOT / "papers.json").exists():
    PAPERS = json.load(open(ROOT / "papers.json", encoding="utf-8"))

ap = argparse.ArgumentParser()
ap.add_argument("--check", action="store_true", help="valider le catalogue et sortir")
ap.add_argument("--skip-books", action="store_true", help="ne pas injecter la navigation")
ARGS = ap.parse_args()

if ARGS.check:
    issues = catalog_lib.problems(ROWS)
    if issues:
        print(f"{len(issues)} problème(s) :")
        for issue in issues:
            print("  -", issue)
        sys.exit(1)
    print(f"catalogue OK : {len(ROWS)} livres")
    sys.exit(0)

groups = catalog_lib.groups(ROWS)
total_pages = sum(r["pages"] for r in ROWS)
book_files = [ROOT / "books" / r["file"] for r in ROWS]
total_bytes = sum(f.stat().st_size for f in book_files if f.exists())
total_mb = round(total_bytes / 1024 / 1024)
avg_mb = round(total_bytes / max(1, len(ROWS)) / 1024 / 1024, 1)
category_count = len(groups)

# ---------- README ----------
lines = [
    "# FastRead",
    "",
    "私人阅读库：把技术书拆成**可读、可查、可自测**的中文单页教程。",
    "",
    f"- **{len(ROWS)} 本**书 · **约 {total_pages:,} 页**原书",
    "- 每个教程是一个独立 HTML 文件，MathJax 已内联，**断网可读**",
    "- 每本含：主线讲解、关键定义/定理/算法、例子、速查表、常见坑",
    "- 数学/理论书含定理盒与公式；系统/编程书含命令、代码与故障案例",
    "- 新转换默认**完整模式**：章节/小节/例子/代码全保留，不设字数上限，并用 `check_coverage.py` 验收",
    *([f"- **{len(PAPERS)} 篇**论文解读 · [论文索引](papers/index.html)"] if PAPERS else []),
    "",
    "打开 [`index.html`](index.html) 选择书籍或论文，也可以直接打开 `books/`、`papers/` 下的文件。",
    "",
    "## 书籍索引",
    "",
]
for cat in groups:
    lines += [f"### {cat}", "", "| 教程 | 作者 | 页数 | 打开 |", "|---|---|---:|---|"]
    for r in groups[cat]:
        title = r["title"]
        if r.get("subtitle"):
            title += f"：{r['subtitle']}"
        lines.append(f"| {title} | {r['author']} | {r['pages']} | [HTML](books/{r['file']}) |")
    lines.append("")

if PAPERS:
    lines += ["## 论文索引", "",
              "| 论文 | 作者 | 会议/年份 | 打开 |", "|---|---|---|---|"]
    for r in sorted(PAPERS, key=lambda x: (-int(x.get("year") or 0), x["title"])):
        venue = str(r.get("venue", ""))
        year = str(r.get("year", ""))
        where = venue if year and year in venue else f"{venue} {year}".strip()
        lines.append(f"| {r['title']} | {r.get('authors','')} | {where} | [HTML](papers/{r['file']}) |")
    lines += ["", "论文索引页：[papers/index.html](papers/index.html)", ""]

lines += [
    "## 使用说明",
    "",
    "- 直接双击 HTML 即可；侧栏目录、搜索、暗色模式、字号、证明折叠都在页面内。",
    "- 顶部有「‹ 书库 ›」：上一本 / 返回索引 / 下一本；关闭页面再打开会回到上次阅读位置。",
    "- 每节标题右侧的 ☆ 收藏该节（侧栏显示 ★）；选中正文可高亮，点击高亮即可移除。两者都只存在本机浏览器里。",
    f"- 每本都是单文件，约 {avg_mb} MB；{len(ROWS)} 本合计约 {total_mb} MB。",
    "- 原书 PDF 不在此仓库中；这里只保存学习版教程。",
    "- `books/Index-Books1.html`、`books/Index-Books2.html` 是两批生成时的原始索引。",
    "",
    "## 生成技能：pdf-book-to-web-tutorial",
    "",
    "把“技术 PDF / EPUB → 中文单页教程”的完整流水线保存在：",
    "",
    "`skill/pdf-book-to-web-tutorial/`",
    "",
    "它包含：从 PDF 提取与分章、并行章节笔记提示词、单文件 HTML 构建、数学公式转义、页面骨架、主题 CSS、交互 JS，以及**内联 MathJax**（因此生成物可离线打开）。",
    "",
    "### 安装到 OpenCode",
    "",
    "```bash",
    "# 方案 A：复制（简单）",
    "mkdir -p ~/.config/opencode/skills",
    "cp -R skill/pdf-book-to-web-tutorial ~/.config/opencode/skills/",
    "",
    "# 方案 B：软链接（推荐；仓库更新后自动生效）",
    "ln -sfn \"$PWD/skill/pdf-book-to-web-tutorial\" ~/.config/opencode/skills/pdf-book-to-web-tutorial",
    "```",
    "",
    "### 怎么触发",
    "",
    "在对话里直接说：",
    "",
    "> 用 `pdf-book-to-web-tutorial` 把这本书做成单页教程",
    "",
    "或在 OpenCode 中加载该 skill。它会按“提取 → 蓝图 → 并行笔记 → 写作 → 构建 → QA → 事实核查”的顺序执行。",
    "",
    "### 手动使用",
    "",
    "```bash",
    "# 1) 提取 PDF：带页码全文 + 按章拆分 + 编号结果统计",
    "python3 skill/pdf-book-to-web-tutorial/scripts/extract_book.py book.pdf work/",
    "",
    "# 2) 在 src/sections/ 写 HTML 片段后，组装单文件",
    "python3 skill/pdf-book-to-web-tutorial/scripts/build_tutorial.py \\",
    "  --sections src/sections --out dist/Book-Tutorial.html \\",
    "  --title \"书名 · 交互教程\" --book-title \"书名\" \\",
    "  --book-subtitle \"副标题\" --short-title \"书名\"",
    "```",
    "",
    "`--dev` 会改用 CDN 加载 MathJax，构建更快，但产物不自包含；正式交付不要加。",
    "",
    "### 技能目录",
    "",
    "| 路径 | 作用 |",
    "|---|---|",
    "| `SKILL.md` | 完整工作流与十个常见坑 |",
    "| `scripts/extract_book.py` | PDF/EPUB → `full.txt`、`chapters/`、`meta.json` |",
    "| `scripts/build_tutorial.py` | sections + shell → 单文件 HTML（内联 CSS/JS/MathJax） |",
    "| `scripts/escape_math.py` | 修复公式里的 `<`、`>`、`&`，并保护代码块 |",
    "| `scripts/check_coverage.py` | 最终覆盖率检测（TOC/章节/术语/长度比） |",
    "| `assets/shell.html` | 侧栏、顶栏、搜索、进度、暗色模式骨架 |",
    "| `assets/theme.css` | 定理盒、速查表、代码块、响应式、打印样式 |",
    "| `assets/app.js` | 目录高亮、搜索、主题、字号、证明折叠 |",
    "| `assets/mathjax-tex-svg.js` | 内联 MathJax，保证离线可用 |",
    "| `references/pipeline.md` | 分阶段细节与子代理提示词 |",
    "| `references/qa-checklist.md` | 浏览器、手机、file:// 离线检查 |",
    "| `references/design-system.md` | 版式、定理盒与交互约定 |",
    "",
    "## 维护",
    "",
    "**第 0 步：查重**（避免把同一本书做两遍）：",
    "",
    "```bash",
    "python3 tools/check_duplicate.py ~/Downloads/Books/新书.pdf",
    "# 退出码 0 = 没找到，可以转换；1 = 已存在/可能重复，先人工确认",
    "```",
    "",
    "新增教程：把 HTML 放进 `books/`，在 `catalog.json` 增加一条记录，然后运行：",
    "",
    "```bash",
    "python3 tools/build_index.py",
    "```",
    "",
    "会重新生成 `README.md` 与 `index.html`。",
]

ADD_BOOK = r"""
## 新增一本书

### 最省事：让 agent 跑

1. 把新 PDF 放到仓库外：

```bash
mkdir -p ~/Downloads/FastRead-inbox
# 把 PDF 放进 FastRead-inbox
```

2. 在 OpenCode 里说：

> 先用 `python3 tools/check_duplicate.py` 对 `~/Downloads/FastRead-inbox/` 里的每本书查重，已存在的跳过；  
> 再用 `pdf-book-to-web-tutorial` 把剩下的 PDF 做成单页教程。  
> 每本输出到 `~/Documents/Default Project/FastRead/books/<英文短名>-Tutorial.html`，  
> 完整覆盖原书章节/小节/例子/代码，不设字数上限；  
> 更新 `catalog.json`、`README.md`、`index.html`，  
> 跑覆盖率检测和 QA，最后提交并 push。

Agent 会依次完成：提取 → 章节蓝图 → 写 sections → 构建单文件 → **覆盖率检测** → QA → 更新索引 → Git 提交。

默认是**完整模式**：章节、小节、编号结果、例子、代码、参数都要保留；不设字数上限，长度服从内容。

### 手动流程

#### 1. 提取

```bash
cd "$HOME/Documents/Default Project/FastRead"
python3 skill/pdf-book-to-web-tutorial/scripts/extract_book.py \
  ~/Downloads/FastRead-inbox/新书.pdf \
  work/新书
```

查看 `work/新书/meta.json`：页数、章节数、`numbered_results_total`。若 `low_text_pages` 很多，先 OCR。

#### 2. 写 sections

在 `work/新书/src/sections/` 下写：

```text
00-hero.html
01-ch1.html
02-ch2.html
...
99-summary.html
```

使用 skill 的类：`chapter`、`lede`、`chap-intro`、`thm def/theorem/lem/ex/rem/warn`、`intuition`、`table-wrap cheat`、`cards`。

参考：

- `skill/pdf-book-to-web-tutorial/SKILL.md`
- `skill/pdf-book-to-web-tutorial/references/pipeline.md`
- `skill/pdf-book-to-web-tutorial/references/design-system.md`

#### 3. 构建

```bash
python3 skill/pdf-book-to-web-tutorial/scripts/build_tutorial.py \
  --sections work/新书/src/sections \
  --out books/New-Book-Tutorial.html \
  --title "新书 · 交互教程" \
  --book-title "新书" \
  --book-subtitle "副标题" \
  --short-title "新书" \
  --stats "<b>12</b> 章 · <b>500</b> 页"
```

默认内联 MathJax，产物约 2.2 MB，可离线打开。正式交付不要加 `--dev`。

#### 4. 覆盖率检测（必须）

```bash
python3 skill/pdf-book-to-web-tutorial/scripts/check_coverage.py \
  --work work/新书 --html books/New-Book-Tutorial.html \
  --report work/新书/coverage-report.md
```

门槛：TOC ≥75%、章节召回 ≥70%、术语召回 ≥30%。报告里的 missing 条目要补内容后重跑，不要改报告。

#### 5. QA

```bash
python3 tools/qa_tutorial.py books/New-Book-Tutorial.html --render
```

应满足：`merror = 0`、无 raw `$$`、无重复 ID、无断链、无未替换占位符、控制台 0 错误。手机 390px 检查见 skill 的 `references/qa-checklist.md`。

#### 6. 更新索引

在 `catalog.json` 增加一条：

```json
{
  "file": "New-Book-Tutorial.html",
  "title": "New Book",
  "subtitle": "A Subtitle",
  "author": "Author Name",
  "pages": 500,
  "category": "数学 · 分析与代数",
  "batch": "Books3"
}
```

可以直接使用现有九类之一；新分类会自动追加到末尾（要控制位置就加进 `tools/catalog_lib.py` 的 `ORDER`）：

- 数学 · 分析与代数
- 优化 · 金融 · 概率
- 逻辑 · 形式方法 · 理论计算机
- 机器学习 · 语言模型
- 系统 · 数据 · 网络
- 安全 · 二进制 · 逆向
- 数值计算 · 工程
- 认知科学 · 哲学
- 经济学

然后重建索引：

```bash
python3 tools/build_index.py
```

会重新生成 `README.md` 与 `index.html`，并给**所有**书刷新「上一本 / 书库 / 下一本」导航、阅读进度、书签与高亮脚本。新书顺序由分类 + 标题自动计算，不需要改其它书。

提交前校验：

```bash
python3 tools/build_index.py --check
```

#### 7. 提交

```bash
git add books/New-Book-Tutorial.html catalog.json README.md index.html
git commit -m "Add New Book tutorial"
git push
```

### 命名约定

- 文件名：`Title-Words-Tutorial.html`，ASCII、连字符、无空格。
- 一本书一个 HTML；配套 `work/` 不提交。
- 不要提交 PDF；`.gitignore` 已忽略 `*.pdf`、`inbox/`、`work/`。

### 详细版

更细的说明、常见坑和 QA 清单见 **[docs/ADDING-BOOKS.md](docs/ADDING-BOOKS.md)**。
"""
idx = lines.index("## 维护")
lines[idx:idx] = ADD_BOOK.strip("\n").split("\n") + [""]

(ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")

# ---------- index.html ----------
CSS = """
:root{--paper:#f4efe4;--paper2:#fffdf7;--paper3:#ece4d4;--ink:#1c1b18;--ink2:#3b372f;--muted:#726a5c;--line:#d8cdb9;--accent:#b23a26;--teal:#11645c;--gold:#9a6f13}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:"Songti SC","Noto Serif SC",Georgia,serif;line-height:1.7;background-image:radial-gradient(circle at 12% 0%,rgba(178,58,38,.04),transparent 40%)}
.wrap{max-width:1180px;margin:0 auto;padding:54px 26px 80px}
.kicker{font-family:ui-sans-serif,system-ui;font-size:11px;letter-spacing:.22em;color:var(--accent);text-transform:uppercase}
h1{font-size:clamp(36px,6vw,64px);line-height:1.05;margin:14px 0 8px;letter-spacing:-.02em}
.sub{color:var(--muted);max-width:46em;margin:0 0 22px}
.stats{display:flex;gap:26px;flex-wrap:wrap;margin:20px 0 26px;padding:14px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);font-family:ui-sans-serif,system-ui}
.stats b{display:block;font-size:20px}.stats span{font-size:10.5px;color:var(--muted);letter-spacing:.08em;text-transform:uppercase}
.tools{display:flex;gap:10px;align-items:center;margin:0 0 30px;flex-wrap:wrap}
.goto{font-family:ui-sans-serif,system-ui;font-size:12.5px;color:var(--teal);text-decoration:none;
border:1px solid var(--line);border-radius:9px;padding:9px 13px;background:var(--paper2)}
.goto:hover{border-color:var(--teal);background:var(--paper3)}
input{width:min(420px,100%);height:42px;border:1px solid var(--line);border-radius:10px;background:var(--paper2);padding:0 14px;font-family:ui-sans-serif,system-ui;font-size:14px;color:var(--ink);outline:none}
input:focus{border-color:var(--teal);box-shadow:0 0 0 3px rgba(17,100,92,.12)}
.hint{font-family:ui-sans-serif,system-ui;font-size:12px;color:var(--muted)}
.crumb{font-family:ui-sans-serif,system-ui;font-size:12px;margin:0 0 14px;color:var(--muted)}
.crumb a{color:var(--teal);text-decoration:none}
footer a{color:var(--teal);text-decoration:none}
.gh{position:fixed;top:16px;right:18px;z-index:60;width:38px;height:38px;border-radius:50%;
display:flex;align-items:center;justify-content:center;background:var(--paper2);border:1px solid var(--line);
color:var(--ink2);text-decoration:none;box-shadow:0 4px 14px rgba(60,45,20,.08);transition:.15s}
.gh:hover{background:var(--paper3);color:var(--ink);transform:translateY(-1px);border-color:#c4b7a0}
@media(max-width:620px){.gh{top:10px;right:10px;width:34px;height:34px}}
@media print{.gh{display:none}}

.continue[hidden]{display:none}
.continue{display:flex;align-items:center;gap:10px;margin:0 0 22px;padding:12px 15px;border:1px solid var(--line);border-left:3px solid var(--teal);border-radius:10px;background:var(--paper2);font-family:ui-sans-serif,system-ui;font-size:13px}
.continue a{color:inherit;text-decoration:none;display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;flex:1}
.continue b{font-weight:700}
.continue span{color:var(--muted);font-size:12px}
.continue button{border:0;background:transparent;color:var(--muted);cursor:pointer;font-size:13px;padding:2px 6px;border-radius:6px}
.continue button:hover{background:var(--paper3);color:var(--ink)}
h2{font-size:21px;margin:38px 0 14px;border-bottom:1px solid var(--line);padding-bottom:8px;display:flex;justify-content:space-between;align-items:baseline}
h2 small{font-family:ui-sans-serif,system-ui;font-size:11px;color:var(--muted);font-weight:400}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:13px}
.thumb{width:62px;flex:0 0 62px;border-radius:4px;box-shadow:0 3px 10px rgba(60,45,20,.18);align-self:flex-start}
.cb{min-width:0;flex:1}
.card{display:flex;gap:14px;background:var(--paper2);border:1px solid var(--line);border-radius:12px;padding:15px 17px;text-decoration:none;color:inherit;transition:.15s}
.card:hover{transform:translateY(-2px);box-shadow:0 10px 26px rgba(60,45,20,.1);border-color:#c4b7a0}
.t{font-weight:700;font-size:15.5px;line-height:1.4}
.s{font-size:12.5px;color:var(--muted);margin-top:3px;line-height:1.5}
.a{font-family:ui-sans-serif,system-ui;font-size:11.5px;color:var(--ink2);margin-top:9px}
.meta{display:flex;gap:10px;margin-top:10px;font-family:ui-sans-serif,system-ui;font-size:10.5px;color:var(--muted);letter-spacing:.03em}
.tag{color:var(--teal)}
footer{margin-top:46px;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-family:ui-sans-serif,system-ui;font-size:12px;display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}
.empty{display:none;color:var(--muted);font-family:ui-sans-serif,system-ui;font-size:14px;margin:30px 0}
"""
parts = []
for cat in groups:
    cards = []
    for r in groups[cat]:
        sub = f'<div class="s">{r["subtitle"]}</div>' if r.get("subtitle") else ""
        slug = r["file"].removesuffix("-Tutorial.html")
        thumb = (f'<img class="thumb" src="../covers/{slug}.jpg" alt="" loading="lazy">'
                 if (ROOT / "covers" / f"{slug}.jpg").exists() else "")
        cards.append(
            f'<a class="card" href="{r["file"]}" data-search="{r["title"]} {r.get("subtitle","")} {r["author"]} {cat}">'
            f'{thumb}<div class="cb"><div class="t">{r["title"]}</div>{sub}'
            f'<div class="a">{r["author"]}</div>'
            f'<div class="meta"><span>{r["pages"]} 页</span><span class="tag">离线 HTML</span></div></div></a>'
        )
    parts.append(
        f'<section class="cat" data-cat="{cat}"><h2>{cat}<small>{len(groups[cat])} 本</small></h2>'
        f'<div class="grid">{"".join(cards)}</div></section>'
    )

GH_LINK = '<a class="gh" href="https://github.com/lulgabc/FastRead" target="_blank" rel="noopener" aria-label="GitHub 项目" title="GitHub · lulgabc/FastRead"><svg viewBox="0 0 16 16" width="19" height="19" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg></a>'

paper_link = (f'<a class="goto" href="../papers/index.html">论文解读 · {len(PAPERS)} 篇 →</a>'
              if PAPERS else "")
html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FastRead · 书籍索引</title><style>{CSS}</style></head><body><a class="gh" href="https://github.com/lulgabc/FastRead" target="_blank" rel="noopener" aria-label="GitHub 项目" title="GitHub · lulgabc/FastRead"><svg viewBox="0 0 16 16" width="19" height="19" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg></a><div class="wrap">
<div class="crumb"><a href="../index.html">← 首页</a> · <b>书籍索引</b></div>
<div class="kicker">FASTREAD · BOOKS</div>
<h1>书籍索引</h1>
<p class="sub">{len(ROWS)} 本技术书的中文单页教程：一条主线、关键例子、速查表与常见坑。每个文件都是独立 HTML，离线可读。</p>
<div class="stats">
  <div><b>{len(ROWS)}</b><span>本书</span></div>
  <div><b>{total_pages:,}</b><span>原书页数</span></div>
  <div><b>{category_count}</b><span>主题分类</span></div>
  <div><b>0</b><span>需要联网</span></div>
</div>
<div class="tools"><input id="q" type="search" placeholder="搜索书名、作者、主题…" aria-label="搜索"><span class="hint" id="hint">输入关键词过滤</span>{paper_link}</div>
<div id="continue" class="continue" hidden></div>
<div id="empty" class="empty">没有匹配的教程。</div>
{"".join(parts)}
<footer><span>FastRead · 书籍索引</span><span><a href="../index.html">首页</a> · <a href="../README.md">README</a> · <a href="../docs/ADDING-BOOKS.md">新增书籍</a> · <a href="../papers/index.html">论文解读</a> · <a href="../skill/pdf-book-to-web-tutorial/SKILL.md">Skill</a></span></footer>
</div>
<script>
const q=document.getElementById('q'), hint=document.getElementById('hint'), empty=document.getElementById('empty');
q.addEventListener('input',()=>{{
  const v=q.value.trim().toLowerCase(); let n=0;
  document.querySelectorAll('section.cat').forEach(sec=>{{
    let m=0;
    sec.querySelectorAll('.card').forEach(c=>{{
      const hit=!v||c.dataset.search.toLowerCase().includes(v);
      c.style.display=hit?'':'none'; if(hit)m++;
    }});
    sec.style.display=m?'':'none'; n+=m;
  }});
  empty.style.display=n?'none':'block';
  hint.textContent=v?`找到 ${{n}} 本`:'输入关键词过滤';
}});
</script>
</body></html>"""
CONTINUE_JS = """
<script>
(function(){
  try{
    var last=JSON.parse(localStorage.getItem('fastread:last')||'null');
    if(!last||!last.file) return;
    var box=document.getElementById('continue');
    var link=document.createElement('a');
    var rel=last.path||('books/'+last.file+'.html');
    link.href=rel.indexOf('books/')===0?rel.slice(6):'../'+rel;
    var b=document.createElement('b');
    b.textContent=String(last.title||last.file).replace(/ · 交互教程$/,'');
    var meta=document.createElement('span');
    meta.textContent='上次读到 '+Math.round((last.pct||0)*100)+'%';
    link.appendChild(document.createTextNode('继续阅读：')); link.appendChild(b); link.appendChild(meta);
    var clear=document.createElement('button');
    clear.type='button'; clear.textContent='×'; clear.title='清除阅读记录';
    clear.setAttribute('aria-label','清除阅读记录');
    clear.addEventListener('click',function(){ try{localStorage.removeItem('fastread:last');}catch(e){} box.hidden=true; });
    box.appendChild(link); box.appendChild(clear); box.hidden=false;
  }catch(e){}
})();
</script>
"""
html = html.replace("</body>", CONTINUE_JS + "</body>", 1)
(ROOT / "books" / "index.html").write_text(html, encoding="utf-8")

LAND_CSS = """
.panels{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:28px 0 10px}
.panel{display:block;background:var(--paper2);border:1px solid var(--line);border-radius:14px;padding:22px 24px;
text-decoration:none;color:inherit;transition:.15s}
.panel:hover{transform:translateY(-2px);box-shadow:0 12px 30px rgba(60,45,20,.1);border-color:#c4b7a0}
.panel .k{font-family:ui-sans-serif,system-ui;font-size:10.5px;letter-spacing:.18em;color:var(--accent);text-transform:uppercase}
.panel h2{border:0;margin:8px 0 6px;padding:0;font-size:25px}
.panel .big{font-size:34px;font-weight:700;line-height:1}
.panel p{color:var(--muted);font-size:13.5px;margin:8px 0 14px}
.panel .go{font-family:ui-sans-serif,system-ui;font-size:12.5px;color:var(--teal)}
.latest{margin-top:30px}
.latest h3{font-size:15px;margin:0 0 10px;font-family:ui-sans-serif,system-ui}
.latest a{display:block;padding:9px 0;border-top:1px solid var(--line);color:inherit;text-decoration:none;font-size:13.5px}
.latest a span{color:var(--muted);font-family:ui-sans-serif,system-ui;font-size:11.5px;margin-left:8px}
.home-block{margin-top:34px}
.block-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:12px}
.block-head h3{font-size:15px;margin:0;font-family:ui-sans-serif,system-ui;letter-spacing:.02em}
.block-head .hint2{font-family:ui-sans-serif,system-ui;font-size:11.5px;color:var(--muted)}
.tl-nav{display:flex;gap:4px}
.tl-nav button{width:28px;height:28px;border:1px solid var(--line);border-radius:7px;background:var(--paper2);
color:var(--muted);cursor:pointer;font-size:16px;line-height:1}
.tl-nav button:hover{background:var(--paper3);color:var(--ink)}
.tl{display:flex;gap:12px;overflow-x:auto;padding:4px 2px 14px;scroll-snap-type:x proximity;cursor:grab;
scrollbar-width:thin;scrollbar-color:#c4b7a0 transparent}
.tl.dragging{cursor:grabbing;scroll-snap-type:none}
.tl::-webkit-scrollbar{height:8px}
.tl::-webkit-scrollbar-thumb{background:#d8cdb9;border-radius:4px}
.tl-card{flex:0 0 158px;cursor:pointer;scroll-snap-align:start;background:var(--paper2);border:1px solid var(--line);
border-radius:11px;text-decoration:none;color:inherit;transition:.15s;overflow:hidden}
.tl-card:hover{transform:translateY(-3px);box-shadow:0 10px 26px rgba(60,45,20,.14);border-color:#c4b7a0}
.tl-cover{aspect-ratio:3/4;background:var(--paper3);overflow:hidden}
.tl-cover img{width:100%;height:100%;object-fit:cover;display:block}
.tl-noimg{display:flex;align-items:center;justify-content:center;color:var(--muted);font-size:12px}
.tl-paper{background:linear-gradient(160deg,#2b3a4a,#1b2430);color:#f4efe4;padding:14px 13px;
display:flex;flex-direction:column;justify-content:space-between}
.tl-paper span{font-family:ui-sans-serif,system-ui;font-size:9.5px;letter-spacing:.2em;opacity:.65}
.tl-paper b{font-size:13px;line-height:1.45;font-weight:600;display:-webkit-box;
-webkit-line-clamp:5;-webkit-box-orient:vertical;overflow:hidden}
.tl-paper em{font-style:normal;font-size:10px;opacity:.7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tl-cap{padding:9px 11px 12px}
.tl-cap time{font-family:ui-sans-serif,system-ui;font-size:10px;color:var(--muted);letter-spacing:.03em}
.tl-title{font-size:12.5px;font-weight:600;line-height:1.35;margin-top:3px;display:-webkit-box;
-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tl-go{display:block;margin-top:5px;font-family:ui-sans-serif,system-ui;font-size:10.5px;
color:var(--teal);opacity:0;transition:.15s}
.tl-card:hover .tl-go{opacity:1}
.tl-card:hover .tl-title{color:var(--teal)}
.tree{margin-top:4px;border-left:1px solid var(--line);padding-left:20px}
.tree-root{font-family:ui-sans-serif,system-ui;font-size:12.5px;color:var(--muted);
margin:0 0 6px -20px;padding-left:20px;position:relative}
.tree-root::before{content:"";position:absolute;left:-5px;top:8px;width:9px;height:9px;
border-radius:50%;background:var(--accent)}
.tree-cat{position:relative;margin:2px 0}
.tree-cat>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:9px;
padding:7px 0;font-family:ui-sans-serif,system-ui;font-size:13px;color:var(--ink2)}
.tree-cat>summary::-webkit-details-marker{display:none}
.tree-cat>summary::before{content:"";position:absolute;left:-20px;top:19px;width:14px;height:1px;
background:var(--line)}
.tree-cat>summary::after{content:"";position:absolute;left:-23px;top:16px;width:6px;height:6px;
border-radius:50%;background:var(--paper);border:1px solid var(--line2)}
.tree-cat>summary:hover .cat-name{color:var(--teal)}
.tree-cat i{width:8px;height:8px;border-radius:2px;flex:0 0 8px}
.cat-name{font-weight:600}
.cat-count{font-size:10.5px;color:var(--muted);background:var(--paper3);
padding:1px 8px;border-radius:999px}
.tree-books{display:flex;flex-wrap:wrap;gap:12px;padding:8px 0 12px 4px}
.leaf{width:104px;text-decoration:none;color:inherit;font-size:11.5px;line-height:1.35}
.leaf img{width:100%;aspect-ratio:3/4;object-fit:cover;border-radius:5px;display:block;
background:var(--paper3);box-shadow:0 3px 10px rgba(60,45,20,.14)}
.leaf span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
margin-top:5px;color:var(--ink2)}
.leaf:hover span{color:var(--teal)}
@media(max-width:760px){.leaf{width:88px}.tree{padding-left:14px}.tree-cat>summary::before{left:-14px;width:9px}
.tree-root{margin-left:-14px;padding-left:14px}}
@media(max-width:760px){.panels{grid-template-columns:1fr}.viz{grid-template-columns:1fr;gap:16px}
.donut{margin:0 auto}}
"""

PALETTE = ["#b23a26", "#11645c", "#9a6f13", "#5a4a78", "#2c567d", "#a3235c",
           "#006647", "#a8551f", "#886616", "#7b4b8f", "#4a4a4a", "#8a3b2e"]

def _added(row):
    return str(row.get("added") or "2026-11-10")

timeline = []
for b in ROWS:
    timeline.append({"date": _added(b), "kind": "书", "href": f'books/{b["file"]}',
                     "title": b["title"], "sub": b["category"]})
for p in PAPERS:
    timeline.append({"date": _added(p), "kind": "论文", "href": f'papers/{p["file"]}',
                     "title": p["title"],
                     "sub": p.get("venue") or "论文"})
timeline.sort(key=lambda e: (e["date"], e["title"]), reverse=True)

def tl_card(e):
    href = esc(e["href"], quote=True)
    title = esc(e["title"])
    if e["kind"] == "书":
        slug = e["href"].removeprefix("books/").removesuffix("-Tutorial.html")
        img = ROOT / "covers" / f"{slug}.jpg"
        media = (f'<div class="tl-cover"><img src="covers/{slug}.jpg" alt="" loading="lazy"></div>'
                 if img.exists() else
                 '<div class="tl-cover tl-noimg">书</div>')
    else:
        short = esc(e["title"][:90] + ("…" if len(e["title"]) > 90 else ""))
        media = (f'<div class="tl-cover tl-paper"><span>PAPER</span>'
                 f'<b>{short}</b><em>{esc(e["sub"])}</em></div>')
    return (f'<a class="tl-card" href="{href}" title="{title}">{media}'
            f'<div class="tl-cap"><time>{esc(e["date"])}</time>'
            f'<div class="tl-title">{title}</div>'
            f'<span class="tl-go">阅读 →</span></div></a>')

tl_cards = "".join(tl_card(e) for e in timeline)

cat_counts = Counter(r["category"] for r in ROWS)
cat_items = sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
total_books = sum(cat_counts.values()) or 1
palette = ["#b23a26", "#11645c", "#9a6f13", "#5a4a78", "#2c567d", "#a3235c",
           "#006647", "#a8551f", "#886616", "#7b4b8f", "#4a4a4a", "#8a3b2e"]
colors = {cat: palette[i % len(palette)] for i, (cat, _n) in enumerate(cat_items)}

cat_blocks = []
for cat, n in cat_items:
    books = sorted([r for r in ROWS if r["category"] == cat],
                   key=lambda r: r["title"].lower())
    leaves = []
    for b in books:
        slug = b["file"].removesuffix("-Tutorial.html")
        leaves.append(
            f'<a class="leaf" href="books/{esc(b["file"], quote=True)}" '
            f'title="{esc(b["title"], quote=True)}">'
            f'<img src="covers/{slug}.jpg" alt="" loading="lazy">'
            f'<span>{esc(b["title"])}</span></a>')
    cat_blocks.append(
        f'<details class="tree-cat" open>'
        f'<summary><i style="background:{colors[cat]}"></i>'
        f'<span class="cat-name">{esc(cat)}</span>'
        f'<span class="cat-count">{n}</span></summary>'
        f'<div class="tree-books">{"".join(leaves)}</div></details>')

tree_html = (
    '<div class="home-block"><div class="block-head"><h3>书籍分类树</h3>'
    '<span class="hint2">点击类别可折叠</span></div>'
    f'<div class="tree"><div class="tree-root">书库 <b>{total_books}</b> 本 · '
    f'{len(cat_items)} 类</div>' + "".join(cat_blocks) + '</div></div>')

timeline_html = (
    '<div class="home-block"><div class="block-head"><h3>新增时间线</h3>'
    '<div class="tl-nav"><button type="button" id="tlPrev" aria-label="向前">‹</button>'
    '<button type="button" id="tlNext" aria-label="向后">›</button></div></div>'
    f'<div class="tl" id="tl">{tl_cards}</div></div>')

HOME_JS = """
<script>
(function(){
  var tl=document.getElementById('tl');
  if(!tl) return;
  var down=false, x0=0, l0=0, moved=false;
  tl.addEventListener('pointerdown', function(e){
    if(e.pointerType && e.pointerType !== 'mouse') return;   // tactile : scroll natif
    down=true; moved=false; x0=e.clientX; l0=tl.scrollLeft; tl.classList.add('dragging');
  });
  window.addEventListener('pointermove', function(e){
    if(!down) return;
    if(Math.abs(e.clientX - x0) > 5) moved=true;
    tl.scrollLeft = l0 - (e.clientX - x0);
  });
  window.addEventListener('pointerup', function(){
    down=false; tl.classList.remove('dragging');
  });
  tl.addEventListener('click', function(e){
    if(moved){ e.preventDefault(); moved=false; }
  }, true);
  var prev=document.getElementById('tlPrev'), next=document.getElementById('tlNext');
  if(prev) prev.addEventListener('click', function(){ tl.scrollBy({left:-440, behavior:'smooth'}); });
  if(next) next.addEventListener('click', function(){ tl.scrollBy({left:440, behavior:'smooth'}); });
})();
</script>
"""

landing = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FastRead · 私人阅读库</title><style>{CSS}{LAND_CSS}</style></head><body>{GH_LINK}<div class="wrap">
<div class="kicker">FASTREAD · PRIVATE READING LIBRARY</div>
<h1>私人阅读库</h1>
<p class="sub">两条独立入口：书籍是系统教程，论文是单篇精读。每个页面都是独立 HTML，公式内联，断网可读。</p>
<div class="stats">
  <div><b>{len(ROWS)}</b><span>本书</span></div>
  <div><b>{total_pages:,}</b><span>原书页数</span></div>
  <div><b>{len(PAPERS)}</b><span>篇论文</span></div>
  <div><b>0</b><span>需要联网</span></div>
</div>
<div class="panels">
  <a class="panel" href="books/index.html">
    <div class="k">BOOKS</div><h2>书籍索引</h2>
    <div class="big">{len(ROWS)} 本</div>
    <p>{category_count} 个主题分类，覆盖数学、物理、逻辑、机器学习、系统、安全、经济与认知科学。</p>
    <div class="go">打开书籍索引 →</div>
  </a>
  <a class="panel" href="papers/index.html">
    <div class="k">PAPERS</div><h2>论文解读</h2>
    <div class="big">{len(PAPERS)} 篇</div>
    <p>问题、方法、实验、局限与复现清单；按年份与标签检索，支持阅读进度、书签与高亮。</p>
    <div class="go">打开论文索引 →</div>
  </a>
</div>
{timeline_html}
{tree_html}
<footer><span>FastRead · 私人阅读库</span><span><a href="README.md">README</a> · <a href="docs/ADDING-BOOKS.md">新增书籍</a> · <a href="docs/ADDING-PAPERS.md">新增论文</a> · <a href="skill/pdf-book-to-web-tutorial/SKILL.md">Skill</a></span></footer>
</div></body></html>"""
landing = landing.replace("</body>", HOME_JS + "</body>", 1)
(ROOT / "index.html").write_text(landing, encoding="utf-8")
print(f"wrote README.md, index.html (landing) and books/index.html "
      f"({len(ROWS)} books, {len(PAPERS)} papers)")

if not ARGS.skip_books:
    subprocess.run([sys.executable, str(ROOT / "tools" / "enhance_books.py")], check=True)
    subprocess.run([sys.executable, str(ROOT / "tools" / "apply_covers.py")], check=True)
