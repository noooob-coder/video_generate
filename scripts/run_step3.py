"""
Run Stage 3 scene matrix and write artifacts to `tmp/`.

Input options:
1) Use existing Step2 trace (`--step2-trace`)
2) Run Step1 + Step2 from `user_input`, then run Step3
3) Auto-load latest Step2 trace if no user_input provided

Outputs (per run):
- 01_conflict_axes.md
- 02_scene_matrix.md
- 03_self_check.json
- 04_trace.json
- 05_retry_report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Iterable, List, Tuple


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models import (  # noqa: E402
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
)
from src.script_generator import (  # noqa: E402
    Stage1Step1Pipeline,
    Stage2CharacterPipeline,
    Stage3SceneMatrixPipeline,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path, find_latest_trace  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_axes_md(artifacts) -> str:
    lines = [
        "# Step3《高张力冲突轴》",
        "",
        "| 轴ID | 力量A | 力量B | 冲突轴 | 冲突源类型 | 爆发条件（不行动将失去Y） |",
        "|---|---|---|---|---|---|",
    ]
    for axis in artifacts.axes:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(axis.axis_id),
                    _md_safe(axis.force_a),
                    _md_safe(axis.force_b),
                    _md_safe(axis.axis_statement),
                    _md_safe(axis.source_type.value),
                    _md_safe(axis.burst_condition),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_scene_matrix_md(artifacts) -> str:
    lines = [
        "# Step3《场景矩阵表》",
        "",
        "| 场次 | 冲突轴（谁vs谁） | 当场选择者 | 时间压力 | 空间（权力结构） | 场景目标 | 表层行动 | 深层选择 | 代价A | 代价B | 逆转点 | 信息重排 | 权力变化 | 升级等级 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in artifacts.scenes:
        space = f"{row.space}（{row.space_power_structure}）"
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(row.conflict_axis),
                    _md_safe(row.forced_chooser),
                    _md_safe(row.time_pressure),
                    _md_safe(space),
                    _md_safe(row.scene_goal),
                    _md_safe(row.surface_action),
                    _md_safe(row.deep_choice),
                    _md_safe(row.cost_a),
                    _md_safe(row.cost_b),
                    _md_safe(row.reversal_point),
                    _md_safe(row.info_rearrangement),
                    _md_safe(row.power_shift),
                    _md_safe(str(row.escalation_level)),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _trace_payload(artifacts) -> dict:
    return {
        "user_input": artifacts.user_input,
        "analysis": artifacts.analysis.model_dump(),
        "card": artifacts.card.model_dump(),
        "conflict_matrix": artifacts.conflict_matrix.model_dump(),
        "character_matrix": [r.model_dump(mode="json") for r in artifacts.character_matrix],
        "dependency_arrows": [a.model_dump() for a in artifacts.dependency_arrows],
        "axes": [a.model_dump(mode="json") for a in artifacts.axes],
        "scenes": [s.model_dump(mode="json") for s in artifacts.scenes],
        "self_check": artifacts.self_check.model_dump(),
    }


def _retry_report_payload(attempt_records: List[dict], max_retries: int) -> dict:
    final = attempt_records[-1] if attempt_records else {}
    return {
        "max_retries": max_retries,
        "attempt_count": len(attempt_records),
        "final_passed": bool(final.get("passed", False)),
        "attempts": attempt_records,
    }


def _print_outputs(paths: Iterable[Path]) -> None:
    print("Wrote outputs:")
    for path in paths:
        print(f"- {path}")


def _find_latest_step2_trace(step2_root: Path) -> Path | None:
    return find_latest_trace(step2_root, "06_trace.json")


def _load_from_step2_trace(
    trace_path: Path,
) -> Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow]]:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    conflict_matrix_payload = data.get("conflict_matrix", data.get("matrix", {}))
    conflict_matrix = ConflictRealitySliceMatrix(**conflict_matrix_payload)
    character_matrix = [CharacterMatrixRole(**item) for item in (data.get("character_matrix") or [])]
    dependency_arrows = [DependencyArrow(**item) for item in (data.get("dependency_arrows") or [])]
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows


def _ensure_step2_from_input(
    user_input: str,
    *,
    seed_top_files: int,
    retrieve_top_files: int,
    containers_n: int | None,
    slot_min: int,
    slot_max: int,
    step2_max_retries: int,
) -> Tuple[InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow]]:
    step1 = Stage1Step1Pipeline()
    step1_artifacts = step1.run(
        user_input,
        seed_top_files=seed_top_files,
        retrieve_top_files=retrieve_top_files,
        containers_n=containers_n,
    )

    step2 = Stage2CharacterPipeline()
    revision_notes: List[str] = []
    step2_artifacts = None
    for _ in range(max(0, int(step2_max_retries)) + 1):
        step2_artifacts = step2.run(
            user_input,
            analysis=step1_artifacts.analysis,
            card=step1_artifacts.card,
            matrix=step1_artifacts.matrix,
            slot_min=slot_min,
            slot_max=slot_max,
            revision_notes=revision_notes,
        )
        if step2_artifacts.self_check.passed:
            break
        revision_notes = list(step2_artifacts.self_check.retry_suggestions)

    return (
        step1_artifacts.analysis,
        step1_artifacts.card,
        step1_artifacts.matrix,
        step2_artifacts.character_matrix,
        step2_artifacts.dependency_arrows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 3 scene matrix and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step2 trace.")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 06_trace.json")
    parser.add_argument("--out-root", type=str, default="tmp/step3", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--axes-min", type=int, default=6, help="Minimum conflict axes.")
    parser.add_argument("--axes-max", type=int, default=12, help="Maximum conflict axes.")
    parser.add_argument("--scenes-min", type=int, default=8, help="Minimum core scenes.")
    parser.add_argument("--scenes-max", type=int, default=15, help="Maximum core scenes.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step3 retries when self-check fails.")

    parser.add_argument("--slot-min", type=int, default=6, help="Used only when Step2 is run from input.")
    parser.add_argument("--slot-max", type=int, default=10, help="Used only when Step2 is run from input.")
    parser.add_argument("--step2-max-retries", type=int, default=2, help="Used only when Step2 is run from input.")
    parser.add_argument("--seed-top-files", type=int, default=8, help="Used only when Step1 is run from input.")
    parser.add_argument("--retrieve-top-files", type=int, default=12, help="Used only when Step1 is run from input.")
    parser.add_argument("--containers-n", type=int, default=None, help="Used only when Step1 is run from input.")
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    analysis = None
    card = None
    conflict_matrix = None
    character_matrix = None
    dependency_arrows = None
    tmp_id_hint = None

    if args.step2_trace:
        trace_path = Path(args.step2_trace).expanduser().resolve()
        if not trace_path.exists():
            raise SystemExit(f"Step2 trace not found: {trace_path}")
        tmp_id_hint = extract_tmp_id_from_path(trace_path)
        user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows = _load_from_step2_trace(trace_path)
    elif user_input:
        analysis, card, conflict_matrix, character_matrix, dependency_arrows = _ensure_step2_from_input(
            user_input,
            seed_top_files=args.seed_top_files,
            retrieve_top_files=args.retrieve_top_files,
            containers_n=args.containers_n,
            slot_min=args.slot_min,
            slot_max=args.slot_max,
            step2_max_retries=args.step2_max_retries,
        )
    else:
        latest = _find_latest_step2_trace(Path("tmp/step2"))
        if latest is None:
            raise SystemExit("No Step2 trace found. Provide user_input or --step2-trace.")
        tmp_id_hint = extract_tmp_id_from_path(latest)
        user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows = _load_from_step2_trace(latest)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step3",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage3SceneMatrixPipeline()
    max_retries = max(0, int(args.max_retries))
    revision_notes: List[str] = []
    attempt_records: List[dict] = []
    artifacts = None

    for attempt in range(max_retries + 1):
        artifacts = pipeline.run(
            user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            dependency_arrows=dependency_arrows,
            axes_min=args.axes_min,
            axes_max=args.axes_max,
            scenes_min=args.scenes_min,
            scenes_max=args.scenes_max,
            revision_notes=revision_notes,
        )
        check = artifacts.self_check
        attempt_records.append(
            {
                "attempt": attempt + 1,
                "passed": check.passed,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = list(check.retry_suggestions)
        print(f"[Step3] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    axes_md = _render_axes_md(artifacts)
    scenes_md = _render_scene_matrix_md(artifacts)
    self_check_json = json.dumps(artifacts.self_check.model_dump(), ensure_ascii=False, indent=2)
    trace_json = json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2)
    retry_report_json = json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2)

    out_axes = run_dir / "01_conflict_axes.md"
    out_scenes = run_dir / "02_scene_matrix.md"
    out_check = run_dir / "03_self_check.json"
    out_trace = run_dir / "04_trace.json"
    out_retry = run_dir / "05_retry_report.json"

    _write_text(out_axes, axes_md)
    _write_text(out_scenes, scenes_md)
    _write_text(out_check, self_check_json)
    _write_text(out_trace, trace_json)
    _write_text(out_retry, retry_report_json)

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_axes, out_scenes, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
