"""LaTeX 导出：把 paper.md 转成 paper.tex（ctex 中文模板）。

同类项目靠赛事模板把「草稿」变成「可提交的排版稿」，
这里做一个轻量版：只转换本流水线论文草稿用到的 Markdown 构造
（标题、段落、列表、表格、图片、代码块、行内/行间公式），
未知构造按普通文本降级处理，不报错。

生成的 .tex 需用 XeLaTeX 编译（ctex 宏包处理中文），
本项目不打包 TeX 环境；没有 TeX 的用户继续用 paper.md 即可。
"""

from __future__ import annotations

import re
from pathlib import Path

_PREAMBLE = r"""% 由 math-modeling-ai 自动生成，请用 XeLaTeX 编译（ctex 处理中文）。
% 这是论文草稿的排版版，数值与表述仍需人工核验后再提交。
\documentclass[UTF8,a4paper,zihao=-4]{ctexart}
\usepackage{geometry}
\geometry{left=2.5cm,right=2.5cm,top=2.5cm,bottom=2.5cm}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{array}
\usepackage{hyperref}
\hypersetup{colorlinks=true,linkcolor=black,urlcolor=blue}
\linespread{1.3}
"""

# 行内公式与代码片段先切出来保护，其余文本再做转义与加粗转换。
_INLINE_TOKEN = re.compile(r"(\$[^$]+\$|`[^`]+`)")


def _escape(text: str) -> str:
    return (text.replace("\\", r"\textbackslash{}")
                .replace("%", r"\%")
                .replace("&", r"\&")
                .replace("#", r"\#")
                .replace("_", r"\_")
                .replace("~", r"\textasciitilde{}")
                .replace("^", r"\textasciicircum{}"))


def _inline(text: str) -> str:
    parts = _INLINE_TOKEN.split(text)
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if part.startswith("$") and part.endswith("$"):
            out.append(part)  # 公式原样保留
        elif part.startswith("`") and part.endswith("`"):
            out.append(r"\texttt{" + _escape(part[1:-1]) + "}")
        else:
            seg = _escape(part)
            seg = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", seg)
            seg = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"\\textit{\1}", seg)
            out.append(seg)
    return "".join(out)


def _is_table_sep(line: str) -> bool:
    return bool(re.fullmatch(r"\|?[\s:|-]+\|?", line.strip())) and "-" in line


def _table_to_tex(rows: list[list[str]]) -> list[str]:
    if not rows:
        return []
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    col_spec = "l" * ncols
    lines = [r"\begin{center}", r"\begin{tabular}{" + col_spec + "}", r"\toprule"]
    header = " & ".join(r"\textbf{" + _inline(c.strip()) + "}" for c in rows[0])
    lines.append(header + r" \\")
    lines.append(r"\midrule")
    for row in rows[1:]:
        lines.append(" & ".join(_inline(c.strip()) for c in row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{center}", ""]
    return lines


def markdown_to_latex(md: str) -> str:
    """把论文草稿 Markdown 转成完整的 LaTeX 文档字符串。"""
    lines = md.splitlines()
    title = "数学建模论文（草稿）"
    body: list[str] = []
    i = 0
    in_abstract = False
    abstract_lines: list[str] = []
    keywords = ""
    section = ""

    def flush_abstract() -> None:
        nonlocal in_abstract
        if in_abstract:
            body.append(r"\begin{abstract}")
            body.extend(abstract_lines)
            if keywords:
                body.append("")
                body.append(r"\noindent\textbf{关键词：}" + _inline(keywords))
            body.append(r"\end{abstract}")
            body.append("")
            in_abstract = False
            abstract_lines.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 代码块 -> verbatim
        if stripped.startswith("```"):
            flush_abstract()
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            body += [r"\begin{verbatim}", *code, r"\end{verbatim}", ""]
            continue

        # 行间公式 $$...$$（单行或多行）原样保留
        if stripped.startswith("$$"):
            flush_abstract()
            if stripped.endswith("$$") and len(stripped) > 4:
                body += [stripped, ""]
                i += 1
            else:
                math = [line]
                i += 1
                while i < len(lines) and "$$" not in lines[i]:
                    math.append(lines[i])
                    i += 1
                if i < len(lines):
                    math.append(lines[i])
                    i += 1
                body += [*math, ""]
            continue

        # 表格
        if stripped.startswith("|") and i + 1 < len(lines) and _is_table_sep(lines[i + 1]):
            flush_abstract()
            rows: list[list[str]] = []
            header = [c for c in stripped.strip("|").split("|")]
            rows.append(header)
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c for c in lines[i].strip().strip("|").split("|")])
                i += 1
            body += _table_to_tex(rows)
            continue

        # 标题
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            if level == 1:
                title = text
                i += 1
                continue
            if text == "摘要":
                section = text
                in_abstract = True
                i += 1
                continue
            if text == "关键词":
                section = text
                i += 1
                continue
            flush_abstract()
            section = text
            cmd = {2: "section", 3: "subsection", 4: "subsubsection"}[level]
            body += [f"\\{cmd}{{{_inline(text)}}}", ""]
            i += 1
            continue

        # 图片（独占一行）-> figure 环境
        m = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if m:
            flush_abstract()
            caption, path = m.group(1).strip(), m.group(2).strip()
            body += [r"\begin{figure}[htbp]", r"\centering",
                     r"\includegraphics[width=0.8\textwidth]{" + path + "}"]
            if caption:
                body.append(r"\caption{" + _inline(caption) + "}")
            body += [r"\end{figure}", ""]
            i += 1
            continue

        # 列表
        if re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+[.、)]\s+", stripped):
            flush_abstract()
            ordered = bool(re.match(r"^\d+[.、)]\s+", stripped))
            env = "enumerate" if ordered else "itemize"
            body.append(r"\begin{" + env + "}")
            while i < len(lines):
                s = lines[i].strip()
                mm = re.match(r"^(?:[-*]|\d+[.、)])\s+(.*)$", s)
                if not mm:
                    break
                body.append(r"\item " + _inline(mm.group(1)))
                i += 1
            body += [r"\end{" + env + "}", ""]
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            i += 1
            continue

        # 引用块（如 MOCK 提示）-> 小字斜体注
        if stripped.startswith(">"):
            flush_abstract()
            note = stripped.lstrip(">").strip()
            if note:
                body += [r"{\small\itshape " + _inline(note) + "}", ""]
            i += 1
            continue

        # 空行
        if not stripped:
            if in_abstract:
                abstract_lines.append("")
            i += 1
            continue

        # 普通段落（合并连续行）
        para = [stripped]
        i += 1
        while i < len(lines):
            s = lines[i].strip()
            if (not s or s.startswith(("#", "|", ">", "```", "$$"))
                    or re.match(r"^[-*]\s+", s) or re.match(r"^\d+[.、)]\s+", s)
                    or re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", s)):
                break
            para.append(s)
            i += 1
        text = "".join(para) if all(len(p) > 0 for p in para) else " ".join(para)
        # 中文段落行间不加空格；含英文长句时由作者在草稿里自行处理
        if section == "关键词" and not keywords:
            keywords = text
            flush_abstract()
        elif in_abstract:
            abstract_lines.append(_inline(text))
        else:
            body += [_inline(text), ""]

    flush_abstract()

    doc = [_PREAMBLE,
           r"\title{" + _inline(title) + "}",
           r"\author{}",
           r"\date{}",
           r"\begin{document}",
           r"\maketitle",
           ""]
    doc += body
    doc.append(r"\end{document}")
    return "\n".join(doc) + "\n"


def export_latex(out_dir: Path) -> Path | None:
    """把 out_dir/paper.md 转成 paper.tex，成功返回路径，无 paper.md 返回 None。"""
    paper = out_dir / "paper.md"
    if not paper.is_file():
        return None
    tex = markdown_to_latex(paper.read_text(encoding="utf-8"))
    target = out_dir / "paper.tex"
    target.write_text(tex, encoding="utf-8")
    return target
