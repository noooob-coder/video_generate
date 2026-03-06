"""
Run Stage 1 - Step 1 (conceptual) and write normalized intermediate artifacts to `tmp/`.

Outputs (per run):
- 01_inspiration_analysis.json
- 02_philosophical_proposition_card.md
- 03_conflict_reality_slice_matrix.md
- 04_trace.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.script_generator import Stage1Step1Pipeline
from tmp_run_layout import build_step_run_dir
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _render_proposition_card_md(card) -> str:
    return "\n".join(
        [
            "# 《哲学命题卡》",
            "",
            f"主张：{card.assertion}",
            f"反主张：{card.counter_assertion}",
            f"困境：{card.dilemma}",
            "",
            f"戏剧问题：{card.dramatic_question}",
            "",
            f"主题关键词：{', '.join(card.theme_keywords)}",
            "",
        ]
    )


def _render_matrix_md(matrix) -> str:
    lines = ["# 《冲突与现实切片矩阵》", ""]
    lines.append("| 价值冲突 \\ 现实容器 | " + " | ".join(matrix.containers) + " |")
    lines.append("|---|" + "|".join(["---"] * len(matrix.containers)) + "|")
    for row in matrix.rows:
        cells = [row.scenes_by_container.get(c, "") for c in matrix.containers]
        lines.append("| " + " | ".join([row.value_conflict] + cells) + " |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 1 Step 1 (conceptual) and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt / inspiration text.")
    parser.add_argument("--out-root", type=str, default="tmp/step1", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--seed-top-files", type=int, default=8, help="How many seed sources to record.")
    parser.add_argument("--retrieve-top-files", type=int, default=12, help="How many retrieved sources to record.")
    parser.add_argument("--containers-n", type=int, default=None, help="How many reality containers to generate.")
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    if not user_input:
        user_input = input("请输入灵感/提示词：").strip()
    if not user_input:
        raise SystemExit("user_input cannot be empty")

    run_dir, tmp_id = build_step_run_dir(out_root=args.out_root, step_name="step1", tmp_id=args.tmp_id)

    pipeline = Stage1Step1Pipeline()
    artifacts = pipeline.run(
        user_input,
        seed_top_files=args.seed_top_files,
        retrieve_top_files=args.retrieve_top_files,
        containers_n=args.containers_n,
    )

    proposition_md = _render_proposition_card_md(artifacts.card)
    matrix_md = _render_matrix_md(artifacts.matrix)

    trace = {
        "user_input": artifacts.user_input,
        "analysis": artifacts.analysis.model_dump(),
        "card": artifacts.card.model_dump(),
        "matrix": artifacts.matrix.model_dump(),
    }

    _write_text(
        run_dir / "01_inspiration_analysis.json",
        json.dumps(trace["analysis"], ensure_ascii=False, indent=2),
    )
    _write_text(run_dir / "02_philosophical_proposition_card.md", proposition_md)
    _write_text(run_dir / "03_conflict_reality_slice_matrix.md", matrix_md)
    _write_text(run_dir / "04_trace.json", json.dumps(trace, ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    print(f"Wrote outputs to: {run_dir}")
    print(f"- {run_dir / '02_philosophical_proposition_card.md'}")
    print(f"- {run_dir / '03_conflict_reality_slice_matrix.md'}")
    print(f"- {run_dir / '04_trace.json'}")


if __name__ == "__main__":
    main()
