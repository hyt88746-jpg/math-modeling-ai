"""验收自检：论文草稿生成后做一轮确定性检查，不调用大模型。

灵感来自同类项目把「验收」做成独立阶段的做法，但这里只做
能用程序判定的检查，把结果写成 verify_report.md 供人工复核：
- 章节完整性：标准章节是否齐全；
- 数值一致性：求解输出中的关键数值是否出现在论文里
  （论文里没有的数值列为警告，提醒人工确认是漏写还是合理省略）；
- 图表引用：论文引用的图片文件是否存在、生成的图表是否都被引用；
- 占位符残留：占位、TODO、待补充等标记的数量；
- 求解状态：求解脚本最终是否运行成功。

检查分三档：通过 / 警告（建议人工看一眼）/ 失败（明确有问题）。
"""

from __future__ import annotations

import re
from pathlib import Path

REQUIRED_SECTIONS = (
    "摘要", "关键词", "问题重述", "问题分析", "模型假设",
    "符号说明", "模型建立与求解", "结果分析", "模型评价与改进", "参考文献",
)

PLACEHOLDER_MARKERS = ("占位", "TODO", "待补充", "待填写", "XXX")

# 关键数值：至少 3 位整数，或带小数点的数；单个小整数（如问题一的「一」对应的 1）
# 噪声太大，不纳入一致性检查。
_NUMBER_RE = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+\.\d+|-?\d{3,}")


def _key_numbers(text: str) -> list[str]:
    """提取文本中的关键数值，去掉千分位逗号后去重保序。"""
    seen: list[str] = []
    for m in _NUMBER_RE.finditer(text):
        num = m.group(0).replace(",", "")
        # 排除年份式的四位数里明显是年份的（1900-2099 且无小数），减少误报
        if re.fullmatch(r"(19|20)\d{2}", num):
            continue
        if num not in seen:
            seen.append(num)
    return seen


def verify_run(out_dir: Path, solve_ok: bool, final_stdout: str) -> dict:
    """对一次运行的产物做验收检查，写 verify_report.md，返回结果摘要。"""
    paper_path = out_dir / "paper.md"
    paper = paper_path.read_text(encoding="utf-8") if paper_path.is_file() else ""

    checks: list[tuple[str, str, str]] = []  # (名称, 状态, 说明) 状态: pass/warn/fail

    # 1. 求解状态
    if solve_ok:
        checks.append(("求解运行", "pass", "求解脚本最终运行成功（退出码 0）。"))
    else:
        checks.append(("求解运行", "fail",
                       "求解脚本最终未能成功运行，论文中的数值不可信，详见 solve_stderr.txt。"))

    # 2. 章节完整性
    missing_sections = [s for s in REQUIRED_SECTIONS
                        if not re.search(rf"^#{{1,3}}\s*{re.escape(s)}", paper, re.M)]
    if not missing_sections:
        checks.append(("章节完整性", "pass",
                       f"标准章节 {len(REQUIRED_SECTIONS)} 个全部齐全。"))
    else:
        checks.append(("章节完整性", "fail",
                       "缺少章节：" + "、".join(missing_sections) + "。"))

    # 3. 数值一致性：求解输出的关键数值应在论文中出现
    stdout_numbers = _key_numbers(final_stdout)
    paper_numbers = set(_key_numbers(paper))
    if not stdout_numbers:
        checks.append(("数值一致性", "warn",
                       "求解输出中没有可核对的关键数值，请人工确认求解是否真的算出了结果。"))
    else:
        missing = [n for n in stdout_numbers if n not in paper_numbers]
        matched = len(stdout_numbers) - len(missing)
        if not missing:
            checks.append(("数值一致性", "pass",
                           f"求解输出的 {len(stdout_numbers)} 个关键数值全部出现在论文中。"))
        else:
            checks.append(("数值一致性", "warn",
                           f"求解输出 {len(stdout_numbers)} 个关键数值中 {matched} 个出现在论文中；"
                           "未出现的有：" + "、".join(missing) +
                           "。请人工确认是漏写，还是中间量合理省略。"))

    # 4. 图表引用
    referenced = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", paper)
    missing_files = [r for r in referenced if not (out_dir / r).is_file()]
    on_disk = sorted(p.name for p in out_dir.glob("*.png"))
    unreferenced = [name for name in on_disk if name not in referenced]
    if missing_files:
        checks.append(("图表引用", "fail",
                       "论文引用了不存在的图片文件：" + "、".join(missing_files) + "。"))
    elif unreferenced:
        checks.append(("图表引用", "warn",
                       "以下图表已生成但论文未引用：" + "、".join(unreferenced) + "。"))
    elif referenced:
        checks.append(("图表引用", "pass",
                       f"论文引用的 {len(referenced)} 张图表文件均存在。"))
    else:
        checks.append(("图表引用", "warn", "论文未引用任何图表；若题目适合配图，建议补充。"))

    # 5. 占位符残留
    placeholder_count = sum(paper.count(m) for m in PLACEHOLDER_MARKERS)
    if placeholder_count == 0:
        checks.append(("占位符残留", "pass", "未发现占位/TODO/待补充等标记。"))
    else:
        checks.append(("占位符残留", "warn",
                       f"发现 {placeholder_count} 处占位标记（占位/TODO/待补充等），"
                       "提交前需逐一替换为真实内容，参考文献占位尤其要注意。"))

    status_label = {"pass": "通过", "warn": "警告", "fail": "失败"}
    counts = {s: sum(1 for _, st, _ in checks if st == s) for s in status_label}
    verdict = "失败" if counts["fail"] else ("有警告" if counts["warn"] else "全部通过")

    lines = [
        "# 验收自检报告",
        "",
        f"结论：**{verdict}**（通过 {counts['pass']} 项，警告 {counts['warn']} 项，"
        f"失败 {counts['fail']} 项）",
        "",
        "本报告由程序自动检查生成，只覆盖能机械判定的问题；",
        "模型是否选对、数值是否合理，仍需人工核验。",
        "",
        "| 检查项 | 结果 | 说明 |",
        "|---|---|---|",
    ]
    for name, status, detail in checks:
        lines.append(f"| {name} | {status_label[status]} | {detail} |")
    lines.append("")
    (out_dir / "verify_report.md").write_text("\n".join(lines), encoding="utf-8")

    return {"verdict": verdict, "counts": counts,
            "checks": [(n, s) for n, s, _ in checks]}
