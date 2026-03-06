"""
Run Stage 2 and write character-matrix artifacts to `tmp/`.

Input options:
1) Use existing Step1 trace (`--step1-trace`)
2) Run Step1 first from `user_input`, then run Step2
3) Auto-load latest Step1 trace if no user_input provided

Outputs (per run):
- 01_slot_list.md
- 02_character_matrix.md
- 03_dependency_arrows.md
- 04_must_choice_scenes.md
- 05_self_check.json
- 06_trace.json
- 07_retry_report.json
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
    ConflictRealitySliceMatrix,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
)
from src.script_generator import Stage1Step1Pipeline, Stage2CharacterPipeline  # noqa: E402
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path, find_latest_trace  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_slot_list_md(artifacts) -> str:
    lines = ["# Step2《槽位清单》", "", "| 代号 | 槽位 | 立场一句话 | 行动性目标 |", "|---|---|---|---|"]
    for idx, slot in enumerate(artifacts.slots):
        code = chr(ord("A") + idx) if idx < 26 else f"R{idx + 1}"
        lines.append(
            f"| {_md_safe(code)} | {_md_safe(slot.slot)} | {_md_safe(slot.stance)} | {_md_safe(slot.actionable_goal)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_character_matrix_md(artifacts) -> str:
    lines = [
        "# Step2《人物矩阵表》",
        "",
        "| 角色/槽位 | 立场一句话（为了X牺牲Y） | 具体目标（可拍） | 欲望（深层） | 恐惧（深层） | 权力资源（牌） | 依赖对象（离不开谁） | 对抗对象（谁阻止我） | 同盟对象（我可换什么） | 可变性标签 | 触发器与升级动作 |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for role in artifacts.character_matrix:
        ally_with_trade = f"{role.ally}（交换：{role.alliance_trade}）"
        trigger_and_action = f"{role.trigger} -> {role.escalation_action}"
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(f"{role.role_code} {role.slot}"),
                    _md_safe(role.stance),
                    _md_safe(role.actionable_goal),
                    _md_safe(role.desire),
                    _md_safe(role.fear),
                    _md_safe(" / ".join(role.power_resources)),
                    _md_safe(" / ".join(role.dependency_targets)),
                    _md_safe(role.antagonist),
                    _md_safe(ally_with_trade),
                    _md_safe(role.variability.value),
                    _md_safe(trigger_and_action),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_dependency_md(artifacts) -> str:
    lines = ["# Step2《依赖箭头图（文本）》", "", "| From | To | 依赖类型 | 原因 |", "|---|---|---|---|"]
    for arrow in artifacts.dependency_arrows:
        lines.append(
            f"| {_md_safe(arrow.source_slot)} | {_md_safe(arrow.target_slot)} | {_md_safe(arrow.dependency_type)} | {_md_safe(arrow.reason)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_scenes_md(artifacts) -> str:
    lines = ["# Step2《必选场景》", ""]
    for scene in artifacts.must_scenes:
        lines.append(f"## {scene.slot}")
        lines.append(scene.scene)
        lines.append("")
    return "\n".join(lines)


def _find_latest_step1_trace(step1_root: Path) -> Path | None:
    return find_latest_trace(step1_root, "04_trace.json")


def _load_from_trace(trace_path: Path) -> Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix]:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    matrix = ConflictRealitySliceMatrix(**data["matrix"])
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return user_input, analysis, card, matrix


def _ensure_step1_from_input(
    user_input: str,
    *,
    seed_top_files: int,
    retrieve_top_files: int,
    containers_n: int | None,
) -> Tuple[InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix]:
    step1 = Stage1Step1Pipeline()
    artifacts = step1.run(
        user_input,
        seed_top_files=seed_top_files,
        retrieve_top_files=retrieve_top_files,
        containers_n=containers_n,
    )
    return artifacts.analysis, artifacts.card, artifacts.matrix


def _trace_payload(artifacts) -> dict:
    return {
        "user_input": artifacts.user_input,
        "analysis": artifacts.analysis.model_dump(),
        "card": artifacts.card.model_dump(),
        "matrix": artifacts.matrix.model_dump(),
        "slots": [slot.model_dump() for slot in artifacts.slots],
        "character_matrix": [row.model_dump(mode="json") for row in artifacts.character_matrix],
        "dependency_arrows": [arrow.model_dump() for arrow in artifacts.dependency_arrows],
        "must_scenes": [scene.model_dump() for scene in artifacts.must_scenes],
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 2 (character matrix) and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step1 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 04_trace.json")
    parser.add_argument("--out-root", type=str, default="tmp/step2", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--slot-min", type=int, default=6, help="Minimum slot count.")
    parser.add_argument("--slot-max", type=int, default=10, help="Maximum slot count.")
    parser.add_argument("--seed-top-files", type=int, default=8, help="Used only when Step1 is run from input.")
    parser.add_argument("--retrieve-top-files", type=int, default=12, help="Used only when Step1 is run from input.")
    parser.add_argument("--containers-n", type=int, default=None, help="Used only when Step1 is run from input.")
    parser.add_argument("--max-retries", type=int, default=2, help="Retries after first Step2 attempt when self-check fails.")
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    analysis = None
    card = None
    matrix = None
    tmp_id_hint = None

    if args.step1_trace:
        trace_path = Path(args.step1_trace).expanduser().resolve()
        if not trace_path.exists():
            raise SystemExit(f"Step1 trace not found: {trace_path}")
        tmp_id_hint = extract_tmp_id_from_path(trace_path)
        user_input, analysis, card, matrix = _load_from_trace(trace_path)
    elif user_input:
        analysis, card, matrix = _ensure_step1_from_input(
            user_input,
            seed_top_files=args.seed_top_files,
            retrieve_top_files=args.retrieve_top_files,
            containers_n=args.containers_n,
        )
    else:
        latest = _find_latest_step1_trace(Path("tmp/step1"))
        if latest is None:
            raise SystemExit("No Step1 trace found. Provide user_input or --step1-trace.")
        tmp_id_hint = extract_tmp_id_from_path(latest)
        user_input, analysis, card, matrix = _load_from_trace(latest)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step2",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage2CharacterPipeline()
    max_retries = max(0, int(args.max_retries))
    revision_notes: List[str] = []
    attempt_records: List[dict] = []
    artifacts = None

    for attempt in range(max_retries + 1):
        artifacts = pipeline.run(
            user_input,
            analysis=analysis,
            card=card,
            matrix=matrix,
            slot_min=args.slot_min,
            slot_max=args.slot_max,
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
        print(f"[Step2] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    slot_md = _render_slot_list_md(artifacts)
    matrix_md = _render_character_matrix_md(artifacts)
    dependency_md = _render_dependency_md(artifacts)
    scenes_md = _render_scenes_md(artifacts)
    self_check_json = json.dumps(artifacts.self_check.model_dump(), ensure_ascii=False, indent=2)
    trace_json = json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2)
    retry_report_json = json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2)

    out_slot = run_dir / "01_slot_list.md"
    out_matrix = run_dir / "02_character_matrix.md"
    out_dependency = run_dir / "03_dependency_arrows.md"
    out_scenes = run_dir / "04_must_choice_scenes.md"
    out_check = run_dir / "05_self_check.json"
    out_trace = run_dir / "06_trace.json"
    out_retry = run_dir / "07_retry_report.json"

    _write_text(out_slot, slot_md)
    _write_text(out_matrix, matrix_md)
    _write_text(out_dependency, dependency_md)
    _write_text(out_scenes, scenes_md)
    _write_text(out_check, self_check_json)
    _write_text(out_trace, trace_json)
    _write_text(out_retry, retry_report_json)

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_slot, out_matrix, out_dependency, out_scenes, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
