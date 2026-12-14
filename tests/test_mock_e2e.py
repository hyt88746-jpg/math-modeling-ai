"""Mock 模式端到端测试：无密钥、无网络即可验证整条流水线。

运行方式（任选其一）：
    python tests/test_mock_e2e.py
    pytest tests/
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mmai.cli import main
from mmai.mock import MockLLM
from mmai.pipeline import run_pipeline

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = REPO_ROOT / "examples" / "example_problem.md"


def test_mock_pipeline_end_to_end():
    problem_text = EXAMPLE.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "run"
        summary = run_pipeline(problem_text, out_dir, MockLLM(), log=lambda *a: None)

        # 求解脚本真的执行成功了
        assert summary["solve_ok"], "mock 求解脚本应运行成功"
        assert summary["attempts"] == 1

        # 全部中间产物齐全
        for name in ("problem.md", "analysis.md", "model_plan.md", "solution.py",
                     "solve_stdout.txt", "solve_stderr.txt", "paper.md",
                     "verify_report.md", "paper.tex"):
            assert (out_dir / name).is_file(), f"缺少产物 {name}"

        # stdout 里有真实数值结果（最优利润由枚举算出）
        stdout = (out_dir / "solve_stdout.txt").read_text(encoding="utf-8")
        assert "最大日利润" in stdout
        assert "2260" in stdout, f"期望最优利润 2260 元，实际输出：\n{stdout}"

        # 论文草稿包含标准章节，并嵌入了求解数值、标注了 mock
        paper = (out_dir / "paper.md").read_text(encoding="utf-8")
        for section in ("## 摘要", "## 关键词", "## 问题重述", "## 问题分析",
                        "## 模型假设", "## 符号说明", "## 模型建立与求解",
                        "## 结果分析", "## 模型评价与改进", "## 参考文献"):
            assert section in paper, f"论文缺少章节 {section}"
        assert "2260" in paper, "论文应嵌入求解得到的真实数值"
        assert "MOCK" in paper, "mock 产物必须明确标注"

        # 验收自检：章节与数值一致性应通过，报告落盘
        assert summary["verify"]["counts"]["fail"] == 0, summary["verify"]
        report = (out_dir / "verify_report.md").read_text(encoding="utf-8")
        assert "数值一致性" in report and "章节完整性" in report

        # LaTeX 导出：ctex 模板、章节与数值齐全
        tex = (out_dir / "paper.tex").read_text(encoding="utf-8")
        assert r"\documentclass" in tex and "ctexart" in tex
        assert r"\begin{abstract}" in tex
        assert "2260" in tex
        assert summary["latex"] is not None


def test_cli_mock_run():
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "cli-run"
        exit_code = main(["run", str(EXAMPLE), "--mock", "--out", str(out_dir)])
        assert exit_code == 0
        assert (out_dir / "paper.md").is_file()


def test_cli_missing_api_key_is_friendly(monkeypatch=None):
    """无密钥且非 mock 时应友好报错并返回非零，而不是抛栈。"""
    import os
    saved = os.environ.pop("MM_API_KEY", None)
    try:
        exit_code = main(["run", str(EXAMPLE)])
        assert exit_code == 2
    finally:
        if saved is not None:
            os.environ["MM_API_KEY"] = saved


if __name__ == "__main__":
    test_mock_pipeline_end_to_end()
    test_cli_mock_run()
    test_cli_missing_api_key_is_friendly()
    print("全部测试通过 ✓")
