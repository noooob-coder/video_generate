"""
Run Stage 14 scene-level dialogue orchestration and write artifacts to `tmp/`.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Iterable, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models import Step13SceneEnvironmentSpec, Step13SelfCheck
from src.script_generator import Stage13SceneEnvironmentPipeline, Stage14DialoguePipeline
from src.script_generator.stage14_dialogue.builder import REQUIRED_LINE_SOURCE_RULES

from run_step13 import (
    Step12Bundle,
    _find_latest_trace,
    _load_step8_trace,
    _load_step9_trace,
    _load_step10_trace,
    _load_step11_trace,
    _load_step12_trace,
    _run_step10_from_step9_bundle,
    _run_step11_from_step10_bundle,
    _run_step12_from_step11_bundle,
    _run_step9_from_step8_bundle,
    _run_until_step8_from_input,
    _unique_strings,
    _validate_step10_bundle,
    _validate_step11_bundle,
    _validate_step12_bundle,
    _validate_step9_bundle,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step13Bundle(Step12Bundle):
    step13_scene_environment_specs: List[Step13SceneEnvironmentSpec]
    step13_self_check: Step13SelfCheck


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _print_outputs(paths: Iterable[Path]) -> None:
    print("Wrote outputs:")
    for p in paths:
        print(f"- {p}")


def _retry_report_payload(attempt_records: List[dict], max_retries: int) -> dict:
    final = attempt_records[-1] if attempt_records else {}
    return {
        "max_retries": max_retries,
        "attempt_count": len(attempt_records),
        "final_passed": bool(final.get("passed", False)),
        "attempts": attempt_records,
    }


def _render_stage_artifact_map_md(bundle: Step13Bundle) -> str:
    lines = [
        "# Step14 Stage Artifact Map",
        "",
        "## Input Summary",
        "- Step1: analysis/card/conflict_matrix ready",
        f"- Step2: character_matrix rows={len(bundle.character_matrix)}",
        f"- Step3: scenes rows={len(bundle.scenes)}",
        f"- Step4: hooks rows={len(bundle.hooks)}, main_chain length={len(bundle.main_chain)}",
        f"- Step5: intensity_rows={len(bundle.intensity_rows)}, retreat_map={len(bundle.retreat_map)}",
        f"- Step6: information_release_table rows={len(bundle.information_release_table)}",
        f"- Step7: emotion_rows rows={len(bundle.emotion_rows)}",
        f"- Step8: scene_overview_matrix rows={len(bundle.scene_overview_matrix)}",
        f"- Step9: scene_expression_sheets rows={len(bundle.scene_expression_sheets)}",
        f"- Step10: scene_skeleton_cards rows={len(bundle.scene_skeleton_cards)}",
        f"- Step11: character_specs rows={len(bundle.character_specs)}",
        f"- Step12: step12_scene_skeleton_cards rows={len(bundle.step12_scene_skeleton_cards)}",
        f"- Step13: step13_scene_environment_specs rows={len(bundle.step13_scene_environment_specs)}",
        f"- Step13 self check passed={bundle.step13_self_check.passed}",
        "",
        "## Step14 Hard Line Source Rules",
        "",
        "| Step14 line source key | Must reference staged outputs |",
        "|---|---|",
    ]
    for field_name, rules in REQUIRED_LINE_SOURCE_RULES.items():
        lines.append(f"| {_md_safe(field_name)} | {_md_safe(' + '.join(rules))} |")
    lines.append("")
    return "\n".join(lines)


def _render_dialogue_plan_matrix_md(rows) -> str:
    lines = [
        "# Step14 Dialogue Plan Matrix",
        "",
        "| Scene | Structure Task | Audience Task | Intensity | Emotion | KIPs | High Pressure Rule |",
        "|---|---|---|---:|---:|---|---|",
    ]
    if not rows:
        lines.append("| - | - | - | - | - | - | - |")
        lines.append("")
        return "\n".join(lines)

    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(row.structure_task),
                    _md_safe(row.audience_task),
                    _md_safe(row.intensity_level),
                    _md_safe(row.emotion_temperature),
                    _md_safe(", ".join(row.kip_targets)),
                    _md_safe("yes" if row.high_pressure_single_payload_rule else "no"),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_scene_dialogue_cards_md(cards) -> str:
    lines = ["# Step14 Scene Dialogue Cards", ""]
    if not cards:
        return "\n".join(lines + ["- No scene dialogue cards generated.", ""])

    for card in cards:
        lines.extend(
            [
                f"## {card.scene_id}",
                "",
                f"- Scene Goal: {card.scene_goal}",
                f"- Forced Choice: {card.forced_choice}",
                f"- Silence Point: {card.silence_point}",
                f"- Ending Hook: {card.ending_hook}",
                "",
                "| Line | Beat | Speaker | Intent | Tactic | Target | Info Function | Action Bind |",
                "|---|---|---|---|---|---|---|---|",
            ]
        )
        for line in card.lines:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_safe(line.line_id),
                        _md_safe(line.beat_id),
                        _md_safe(line.speaker),
                        _md_safe(line.intent),
                        _md_safe(line.tactic),
                        _md_safe(line.target),
                        _md_safe(line.info_function),
                        _md_safe(line.action_bind),
                    ]
                )
                + " |"
            )
            lines.append(f"> {line.utterance}")
        if not card.lines:
            lines.append("| - | - | - | - | - | - | - | - |")
        lines.append("")
    return "\n".join(lines)


def _render_line_source_map_md(rows) -> str:
    lines = [
        "# Step14 Line Source Map",
        "",
        "| Line | Scene | Source Refs |",
        "|---|---|---|",
    ]
    if not rows:
        lines.append("| - | - | - |")
        lines.append("")
        return "\n".join(lines)

    for row in rows:
        lines.append(
            f"| {_md_safe(row.line_id)} | {_md_safe(row.scene_id)} | {_md_safe(', '.join(row.source_refs))} |"
        )
    lines.append("")
    return "\n".join(lines)


def _to_json(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_to_json(x) for x in value]
    if isinstance(value, tuple):
        return [_to_json(x) for x in value]
    if isinstance(value, dict):
        return {k: _to_json(v) for k, v in value.items()}
    return value


def _trace_payload(artifacts) -> dict:
    return {k: _to_json(v) for k, v in artifacts.__dict__.items()}


def _load_step13_trace(path: Path) -> Step13Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    sidecar_step12 = path.parent.parent / "step12" / "03_trace.json"
    if sidecar_step12.exists():
        step12_bundle = _load_step12_trace(sidecar_step12)
    else:
        step12_bundle = _load_step12_trace(path)

    specs = [Step13SceneEnvironmentSpec(**x) for x in (data.get("step13_scene_environment_specs") or [])]
    step13_check_raw = data.get("step13_self_check") or data.get("self_check") or {}
    if not isinstance(step13_check_raw, dict) or not step13_check_raw:
        step13_check_raw = {
            "has_scene_specs": bool(specs),
            "has_open_scene_tags": False,
            "has_full_observable_inventory": False,
            "has_zero_missing_observation": False,
            "has_state_timeline_per_observation": False,
            "has_capture_method_per_observation": False,
            "has_scene_specific_adaptive_modules": False,
            "has_executable_build_recipe": False,
            "has_full_source_traceability": False,
            "passed": False,
            "notes": ["step13 self_check missing in step13 trace."],
            "retry_suggestions": ["Regenerate Step13 before loading Step14."],
        }
    return Step13Bundle(
        **step12_bundle.__dict__,
        step13_scene_environment_specs=specs,
        step13_self_check=Step13SelfCheck(**step13_check_raw),
    )


def _run_step13_from_step12_bundle(bundle: Step12Bundle, *, max_retries: int) -> Step13Bundle:
    pipeline = Stage13SceneEnvironmentPipeline()
    revision_notes: List[str] = []
    artifacts = None

    for _ in range(max(0, int(max_retries)) + 1):
        artifacts = pipeline.run(
            bundle.user_input,
            analysis=bundle.analysis,
            card=bundle.card,
            conflict_matrix=bundle.conflict_matrix,
            character_matrix=bundle.character_matrix,
            dependency_arrows=bundle.dependency_arrows,
            axes=bundle.axes,
            scenes=bundle.scenes,
            causal_cards=bundle.causal_cards,
            hooks=bundle.hooks,
            candidate_edges=bundle.candidate_edges,
            weak_edges=bundle.weak_edges,
            main_chain=bundle.main_chain,
            subline_reflows=bundle.subline_reflows,
            node_table=bundle.node_table,
            intensity_rows=bundle.intensity_rows,
            retreat_map=bundle.retreat_map,
            irreversible_nodes=bundle.irreversible_nodes,
            rhythm_plan=bundle.rhythm_plan,
            amplifier_log=bundle.amplifier_log,
            emotion_map=bundle.emotion_map,
            cognitive_objects=bundle.cognitive_objects,
            kips=bundle.kips,
            kip_question_map=bundle.kip_question_map,
            information_release_table=bundle.information_release_table,
            mislead_overturn_map=bundle.mislead_overturn_map,
            emotion_rows=bundle.emotion_rows,
            curve_plan=bundle.curve_plan,
            scene_overview_matrix=bundle.scene_overview_matrix,
            peak_alignment_report=bundle.peak_alignment_report,
            high_pressure_load_fixes=bundle.high_pressure_load_fixes,
            retreat_emotion_sync_records=bundle.retreat_emotion_sync_records,
            info_misalignment_design=bundle.info_misalignment_design,
            theme_coupling_notes=bundle.theme_coupling_notes,
            climax_structure_confirmation=bundle.climax_structure_confirmation,
            global_expression_rules=bundle.global_expression_rules,
            segment_expression_strategies=bundle.segment_expression_strategies,
            scene_expression_sheets=bundle.scene_expression_sheets,
            consistency_report=bundle.consistency_report,
            scene_skeleton_cards=bundle.scene_skeleton_cards,
            chain_check_report=bundle.chain_check_report,
            pressure_test_report=bundle.pressure_test_report,
            step10_self_check=bundle.step10_self_check,
            pressure_self_check=bundle.pressure_self_check,
            character_specs=bundle.character_specs,
            step11_self_check=bundle.step11_self_check,
            step12_scene_skeleton_cards=bundle.step12_scene_skeleton_cards,
            step12_self_check=bundle.step12_self_check,
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = _unique_strings(list(artifacts.self_check.retry_suggestions))

    return Step13Bundle(
        **bundle.__dict__,
        step13_scene_environment_specs=list(artifacts.step13_scene_environment_specs),
        step13_self_check=artifacts.self_check,
    )


def _validate_step13_bundle(bundle: Step13Bundle) -> None:
    missing: List[str] = []
    if not bundle.character_matrix:
        missing.append("character_matrix")
    if not bundle.information_release_table:
        missing.append("information_release_table")
    if not bundle.emotion_rows:
        missing.append("emotion_rows")
    if not bundle.scene_overview_matrix:
        missing.append("scene_overview_matrix")
    if not bundle.scene_expression_sheets:
        missing.append("scene_expression_sheets")
    if not bundle.scene_skeleton_cards:
        missing.append("scene_skeleton_cards")
    if not bundle.character_specs:
        missing.append("character_specs")
    if not bundle.step12_scene_skeleton_cards:
        missing.append("step12_scene_skeleton_cards")
    if not bundle.step13_scene_environment_specs:
        missing.append("step13_scene_environment_specs")
    if missing:
        raise SystemExit("step14 inputs missing required fields: " + ", ".join(missing) + ".")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 14 scene dialogue orchestration and write artifacts.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step13 trace.")
    parser.add_argument("--step8-trace", type=str, default=None, help="Path to Step8 trace (09_trace.json).")
    parser.add_argument("--step9-trace", type=str, default=None, help="Path to Step9 trace (06_trace.json).")
    parser.add_argument("--step10-trace", type=str, default=None, help="Path to Step10 trace (04_trace.json).")
    parser.add_argument("--step11-trace", type=str, default=None, help="Path to Step11 trace (03_trace.json).")
    parser.add_argument("--step12-trace", type=str, default=None, help="Path to Step12 trace (03_trace.json).")
    parser.add_argument("--step13-trace", type=str, default=None, help="Path to Step13 trace (03_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step14")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--step13-max-retries", type=int, default=2)
    parser.add_argument("--step12-max-retries", type=int, default=2)
    parser.add_argument("--step11-max-retries", type=int, default=2)
    parser.add_argument("--step10-max-retries", type=int, default=1)
    parser.add_argument("--step9-max-retries", type=int, default=1)
    parser.add_argument(
        "--step11-worker-max-concurrency",
        type=int,
        default=None,
        help="Override Step11 character worker concurrency when Step14 needs to auto-run Step11.",
    )
    parser.add_argument(
        "--step11-module-batch-size",
        type=int,
        default=None,
        help="Optional Step11 module batch size when Step14 needs to auto-run Step11.",
    )

    parser.add_argument("--slot-min", type=int, default=6)
    parser.add_argument("--slot-max", type=int, default=10)
    parser.add_argument("--step2-max-retries", type=int, default=2)
    parser.add_argument("--axes-min", type=int, default=6)
    parser.add_argument("--axes-max", type=int, default=12)
    parser.add_argument("--scenes-min", type=int, default=8)
    parser.add_argument("--scenes-max", type=int, default=15)
    parser.add_argument("--step3-max-retries", type=int, default=2)
    parser.add_argument("--step4-max-retries", type=int, default=2)
    parser.add_argument("--step5-max-retries", type=int, default=2)
    parser.add_argument("--step6-max-retries", type=int, default=2)
    parser.add_argument("--step7-max-retries", type=int, default=2)
    parser.add_argument("--step8-max-retries", type=int, default=2)
    parser.add_argument("--seed-top-files", type=int, default=8)
    parser.add_argument("--retrieve-top-files", type=int, default=12)
    parser.add_argument("--containers-n", type=int, default=None)
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    bundle: Optional[Step13Bundle] = None
    tmp_id_hint = None

    if user_input:
        step8_bundle = _run_until_step8_from_input(user_input, args)
        step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
        _validate_step9_bundle(step9_bundle)
        step10_bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)
        _validate_step10_bundle(step10_bundle)
        step11_bundle = _run_step11_from_step10_bundle(
            step10_bundle,
            max_retries=args.step11_max_retries,
            worker_max_concurrency=args.step11_worker_max_concurrency,
            module_batch_size=args.step11_module_batch_size,
        )
        _validate_step11_bundle(step11_bundle)
        step12_bundle = _run_step12_from_step11_bundle(step11_bundle, max_retries=args.step12_max_retries)
        _validate_step12_bundle(step12_bundle)
        bundle = _run_step13_from_step12_bundle(step12_bundle, max_retries=args.step13_max_retries)
    else:
        if args.step13_trace:
            p13 = Path(args.step13_trace).expanduser().resolve()
            if not p13.exists():
                raise SystemExit(f"Step13 trace not found: {p13}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p13)
            bundle = _load_step13_trace(p13)
        else:
            latest13 = _find_latest_trace(Path("tmp/step13"), "03_trace.json")
            if latest13 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest13)
                bundle = _load_step13_trace(latest13)

        if bundle is None:
            step12_bundle: Optional[Step12Bundle] = None
            if args.step12_trace:
                p12 = Path(args.step12_trace).expanduser().resolve()
                if not p12.exists():
                    raise SystemExit(f"Step12 trace not found: {p12}")
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p12)
                step12_bundle = _load_step12_trace(p12)
            else:
                latest12 = _find_latest_trace(Path("tmp/step12"), "03_trace.json")
                if latest12 is not None:
                    tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest12)
                    step12_bundle = _load_step12_trace(latest12)

            if step12_bundle is None:
                step11_bundle = None
                if args.step11_trace:
                    p11 = Path(args.step11_trace).expanduser().resolve()
                    if not p11.exists():
                        raise SystemExit(f"Step11 trace not found: {p11}")
                    tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p11)
                    step11_bundle = _load_step11_trace(p11)
                else:
                    latest11 = _find_latest_trace(Path("tmp/step11"), "03_trace.json")
                    if latest11 is not None:
                        tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest11)
                        step11_bundle = _load_step11_trace(latest11)

                if step11_bundle is None:
                    step10_bundle = None
                    if args.step10_trace:
                        p10 = Path(args.step10_trace).expanduser().resolve()
                        if not p10.exists():
                            raise SystemExit(f"Step10 trace not found: {p10}")
                        tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p10)
                        step10_bundle = _load_step10_trace(p10)
                    else:
                        latest10 = _find_latest_trace(Path("tmp/step10"), "04_trace.json")
                        if latest10 is not None:
                            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest10)
                            step10_bundle = _load_step10_trace(latest10)

                    if step10_bundle is None:
                        step9_bundle = None
                        if args.step9_trace:
                            p9 = Path(args.step9_trace).expanduser().resolve()
                            if not p9.exists():
                                raise SystemExit(f"Step9 trace not found: {p9}")
                            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p9)
                            step9_bundle = _load_step9_trace(p9)
                        else:
                            latest9 = _find_latest_trace(Path("tmp/step9"), "06_trace.json")
                            if latest9 is not None:
                                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest9)
                                step9_bundle = _load_step9_trace(latest9)

                        if step9_bundle is None:
                            if args.step8_trace:
                                p8 = Path(args.step8_trace).expanduser().resolve()
                                if not p8.exists():
                                    raise SystemExit(f"Step8 trace not found: {p8}")
                                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p8)
                                step8_bundle = _load_step8_trace(p8)
                            else:
                                latest8 = _find_latest_trace(Path("tmp/step8"), "09_trace.json")
                                if latest8 is None:
                                    raise SystemExit(
                                        "No Step13/Step12/Step11/Step10/Step9/Step8 trace found. Provide user_input or --step13-trace."
                                    )
                                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest8)
                                step8_bundle = _load_step8_trace(latest8)
                            step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
                        _validate_step9_bundle(step9_bundle)
                        step10_bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)

                    _validate_step10_bundle(step10_bundle)
                    step11_bundle = _run_step11_from_step10_bundle(
                        step10_bundle,
                        max_retries=args.step11_max_retries,
                        worker_max_concurrency=args.step11_worker_max_concurrency,
                        module_batch_size=args.step11_module_batch_size,
                    )

                _validate_step11_bundle(step11_bundle)
                step12_bundle = _run_step12_from_step11_bundle(step11_bundle, max_retries=args.step12_max_retries)

            _validate_step12_bundle(step12_bundle)
            bundle = _run_step13_from_step12_bundle(step12_bundle, max_retries=args.step13_max_retries)

    _validate_step13_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step14",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage14DialoguePipeline()
    revision_notes: List[str] = []
    attempt_records: List[dict] = []
    max_retries = max(0, int(args.max_retries))
    artifacts = None

    for attempt in range(max_retries + 1):
        artifacts = pipeline.run(
            bundle.user_input,
            analysis=bundle.analysis,
            card=bundle.card,
            conflict_matrix=bundle.conflict_matrix,
            character_matrix=bundle.character_matrix,
            dependency_arrows=bundle.dependency_arrows,
            axes=bundle.axes,
            scenes=bundle.scenes,
            causal_cards=bundle.causal_cards,
            hooks=bundle.hooks,
            candidate_edges=bundle.candidate_edges,
            weak_edges=bundle.weak_edges,
            main_chain=bundle.main_chain,
            subline_reflows=bundle.subline_reflows,
            node_table=bundle.node_table,
            intensity_rows=bundle.intensity_rows,
            retreat_map=bundle.retreat_map,
            irreversible_nodes=bundle.irreversible_nodes,
            rhythm_plan=bundle.rhythm_plan,
            amplifier_log=bundle.amplifier_log,
            emotion_map=bundle.emotion_map,
            cognitive_objects=bundle.cognitive_objects,
            kips=bundle.kips,
            kip_question_map=bundle.kip_question_map,
            information_release_table=bundle.information_release_table,
            mislead_overturn_map=bundle.mislead_overturn_map,
            emotion_rows=bundle.emotion_rows,
            curve_plan=bundle.curve_plan,
            scene_overview_matrix=bundle.scene_overview_matrix,
            peak_alignment_report=bundle.peak_alignment_report,
            high_pressure_load_fixes=bundle.high_pressure_load_fixes,
            retreat_emotion_sync_records=bundle.retreat_emotion_sync_records,
            info_misalignment_design=bundle.info_misalignment_design,
            theme_coupling_notes=bundle.theme_coupling_notes,
            climax_structure_confirmation=bundle.climax_structure_confirmation,
            global_expression_rules=bundle.global_expression_rules,
            segment_expression_strategies=bundle.segment_expression_strategies,
            scene_expression_sheets=bundle.scene_expression_sheets,
            consistency_report=bundle.consistency_report,
            scene_skeleton_cards=bundle.scene_skeleton_cards,
            chain_check_report=bundle.chain_check_report,
            pressure_test_report=bundle.pressure_test_report,
            step10_self_check=bundle.step10_self_check,
            pressure_self_check=bundle.pressure_self_check,
            character_specs=bundle.character_specs,
            step11_self_check=bundle.step11_self_check,
            step12_scene_skeleton_cards=bundle.step12_scene_skeleton_cards,
            step12_self_check=bundle.step12_self_check,
            step13_scene_environment_specs=bundle.step13_scene_environment_specs,
            step13_self_check=bundle.step13_self_check,
            revision_notes=revision_notes,
        )
        check = artifacts.self_check
        attempt_records.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(list(check.retry_suggestions))

    out_map = run_dir / "00_stage_artifact_map.md"
    out_plan = run_dir / "01_dialogue_plan_matrix.md"
    out_cards = run_dir / "02_scene_dialogue_cards.md"
    out_line_map = run_dir / "03_line_source_map.md"
    out_gate = run_dir / "04_step10_gate_report.json"
    out_rewrite = run_dir / "05_targeted_rewrite_actions.json"
    out_check = run_dir / "06_self_check.json"
    out_trace = run_dir / "07_trace.json"
    out_retry = run_dir / "08_retry_report.json"

    _write_text(out_map, _render_stage_artifact_map_md(bundle))
    _write_text(out_plan, _render_dialogue_plan_matrix_md(artifacts.dialogue_plan_matrix))
    _write_text(out_cards, _render_scene_dialogue_cards_md(artifacts.scene_dialogue_cards))
    _write_text(out_line_map, _render_line_source_map_md(artifacts.line_source_map))
    _write_text(out_gate, json.dumps(artifacts.step10_gate_report.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_rewrite, json.dumps([x.model_dump(mode="json") for x in artifacts.targeted_rewrite_actions], ensure_ascii=False, indent=2))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_map, out_plan, out_cards, out_line_map, out_gate, out_rewrite, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()

