"""命令行入口：python -m mmai run <题目文件> [--out 目录] [--mock] [--max-fix N]"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from .llm import LLMClient, LLMError
from .mock import MockLLM
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mmai",
        description="数学建模 AI 自动化流水线：题目分析 → 模型方案 → 代码求解 → 论文草稿",
    )
    parser.add_argument("--version", action="version", version=f"mmai {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="对一道题目运行完整流水线")
    run.add_argument("problem_file", help="题目文件路径（.md 或 .txt，UTF-8 编码）")
    run.add_argument("--out", default=None,
                     help="输出目录（默认 runs/<时间戳>/）")
    run.add_argument("--mock", action="store_true",
                     help="演示模式：不调用真实大模型，用预置回复跑通流程（无需 API 密钥）")
    run.add_argument("--max-fix", type=int, default=3,
                     help="求解代码运行失败时，自动修复重试的最大次数（默认 3）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "run":
        problem_path = Path(args.problem_file)
        if not problem_path.is_file():
            print(f"错误：找不到题目文件 {problem_path}", file=sys.stderr)
            return 2
        problem_text = problem_path.read_text(encoding="utf-8", errors="replace")

        if args.mock:
            client = MockLLM()
            print("演示模式（--mock）：使用预置回复，不调用真实大模型。")
        else:
            try:
                client = LLMClient.from_env()
            except LLMError as exc:
                print(f"错误：{exc}", file=sys.stderr)
                return 2
            print(f"使用模型 {client.model}（{client.base_url}）")

        out_dir = Path(args.out) if args.out else Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S")
        print(f"题目：{problem_path}    输出目录：{out_dir}")

        try:
            summary = run_pipeline(problem_text, out_dir, client, max_fix=args.max_fix)
        except LLMError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 1

        print("\n完成。产物清单：")
        for name in summary["files"]:
            print(f"  - {out_dir / name}")
        verify = summary.get("verify") or {}
        if verify:
            print(f"\n验收自检：{verify['verdict']}（详见 {out_dir / 'verify_report.md'}）")
        if summary["solve_ok"]:
            print(f"求解成功，论文草稿在 {out_dir / 'paper.md'}，"
                  f"LaTeX 版在 {out_dir / 'paper.tex'}，请人工核验数值与表述后再使用。")
            return 0
        print(f"\n注意：求解代码最终未能成功运行，请查看 {out_dir / 'solve_stderr.txt'}。")
        return 1

    return 0
