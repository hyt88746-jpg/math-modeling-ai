"""流水线编排：题目分析 → 模型方案 → 代码求解（带自动修复）→ 论文草稿。

每个阶段的产物都落盘到运行目录，方便人工检查每一步的质量，
而不是只拿到一篇无法追溯的论文。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from . import prompts
from .latex_export import export_latex
from .verify import verify_run

SOLVE_TIMEOUT = 120  # 秒


def extract_code(text: str) -> str:
    """从模型回复中提取 Python 代码块；没有代码块时把整段文本当代码。"""
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    if m:
        return m.group(1).strip() + "\n"
    return text.strip() + "\n"


def _run_solution(out_dir: Path) -> tuple[int, str, str]:
    """在运行目录里执行 solution.py，返回 (退出码, stdout, stderr)。"""
    try:
        proc = subprocess.run(
            [sys.executable, "solution.py"],
            cwd=out_dir,
            capture_output=True,
            text=True,
            timeout=SOLVE_TIMEOUT,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return -1, stdout, f"运行超时（>{SOLVE_TIMEOUT} 秒），已终止。"


def run_pipeline(problem_text: str, out_dir: Path, client,
                 max_fix: int = 3, log=print) -> dict:
    """执行完整流水线。client 只需有 chat(system, user) 方法（真实或 mock 均可）。

    返回摘要 dict：out_dir / solve_ok / attempts / charts / files。
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "problem.md").write_text(problem_text, encoding="utf-8")

    # 阶段 1：题目分析
    log("[1/5] 题目分析中……")
    analysis = client.chat(prompts.SYSTEM, prompts.ANALYZE.format(problem=problem_text))
    (out_dir / "analysis.md").write_text(analysis, encoding="utf-8")
    log("      ✓ 已保存 analysis.md")

    # 阶段 2：模型方案
    log("[2/5] 设计模型方案中……")
    model_plan = client.chat(
        prompts.SYSTEM,
        prompts.MODEL.format(problem=problem_text, analysis=analysis,
                             model_guide=prompts.MODEL_GUIDE),
    )
    (out_dir / "model_plan.md").write_text(model_plan, encoding="utf-8")
    log("      ✓ 已保存 model_plan.md")

    # 阶段 3：生成求解代码并执行，失败则把报错喂回模型修复
    log("[3/5] 生成求解代码并运行中……")
    reply = client.chat(
        prompts.SYSTEM,
        prompts.SOLVE.format(problem=problem_text, analysis=analysis, model_plan=model_plan),
    )
    code = extract_code(reply)

    stdout_log: list[str] = []
    stderr_log: list[str] = []
    solve_ok = False
    final_stdout = ""
    attempts = 0
    for attempt in range(max_fix + 1):
        attempts = attempt + 1
        (out_dir / "solution.py").write_text(code, encoding="utf-8")
        returncode, stdout, stderr = _run_solution(out_dir)
        stdout_log.append(f"===== 第 {attempts} 次运行（退出码 {returncode}）=====\n{stdout}")
        stderr_log.append(f"===== 第 {attempts} 次运行（退出码 {returncode}）=====\n{stderr}")
        final_stdout = stdout
        if returncode == 0:
            solve_ok = True
            log(f"      ✓ 求解成功（第 {attempts} 次运行），已保存 solution.py 与运行日志")
            break
        if attempt < max_fix:
            log(f"      ✗ 第 {attempts} 次运行失败，把报错发回模型修复（{attempt + 1}/{max_fix}）……")
            reply = client.chat(
                prompts.SYSTEM,
                prompts.FIX.format(code=code, stderr=stderr[-4000:]),
            )
            code = extract_code(reply)
        else:
            log(f"      ✗ 求解在 {attempts} 次尝试后仍失败，详见 solve_stderr.txt；"
                "论文草稿中会如实注明。")

    (out_dir / "solve_stdout.txt").write_text("\n".join(stdout_log), encoding="utf-8")
    (out_dir / "solve_stderr.txt").write_text("\n".join(stderr_log), encoding="utf-8")

    charts = sorted(p.name for p in out_dir.glob("*.png"))
    if charts:
        log(f"      ✓ 生成图表：{', '.join(charts)}")

    # 阶段 4：论文草稿（嵌入真实求解数值与图表引用）
    log("[4/5] 撰写论文草稿中……")
    paper = client.chat(
        prompts.SYSTEM,
        prompts.PAPER.format(
            problem=problem_text,
            analysis=analysis,
            model_plan=model_plan,
            stdout=final_stdout.strip() or "（求解无输出）",
            charts="\n".join(charts) if charts else "（无）",
        ),
    )
    (out_dir / "paper.md").write_text(paper, encoding="utf-8")
    log("      ✓ 已保存 paper.md")

    # 阶段 5：验收自检 + LaTeX 导出（确定性处理，不调用大模型）
    log("[5/5] 验收自检与 LaTeX 导出中……")
    verify = verify_run(out_dir, solve_ok, final_stdout)
    log(f"      ✓ 验收结论：{verify['verdict']}，详见 verify_report.md")
    tex_path = export_latex(out_dir)
    if tex_path is not None:
        log("      ✓ 已导出 paper.tex（用 XeLaTeX 编译）")

    files = sorted(p.name for p in out_dir.iterdir() if p.is_file())
    return {
        "out_dir": str(out_dir),
        "solve_ok": solve_ok,
        "attempts": attempts,
        "charts": charts,
        "files": files,
        "verify": verify,
        "latex": str(tex_path) if tex_path else None,
    }
