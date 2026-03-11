"""
Run Stage 13 scene environment system and write artifacts to `tmp/`.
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

from src.models import Step12SceneSkeletonCard, Step12SelfCheck
from src.script_generator import Stage12SceneSkeletonPipeline, Stage13SceneEnvironmentPipeline
from src.script_generator.stage13_scene_environment.builder import STEP13_REQUIRED_SOURCE_RULES

from run_step12 import (
    Step11Bundle,
    _find_latest_trace,
    _load_step8_trace,
    _load_step9_trace,
    _load_step10_trace,
    _load_step11_trace,
    _run_step10_from_step9_bundle,
    _run_step11_from_step10_bundle,
    _run_step9_from_step8_bundle,
    _run_until_step8_from_input,
    _unique_strings,
    _validate_step10_bundle,
    _validate_step11_bundle,
    _validate_step9_bundle,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step12Bundle(Step11Bundle):
    step12_scene_skeleton_cards: List[Step12SceneSkeletonCard]
    step12_self_check: Step12SelfCheck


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


def _render_stage_artifact_map_md(bundle: Step12Bundle) -> str:
    lines = [
        "# Step13 Stage Artifact Map",
        "",
        "## Input Summary",
        f"- Step1: analysis/card/conflict_matrix ready",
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
        f"- Step12 self check passed={bundle.step12_self_check.passed}",
        "",
        "## Step13 Hard Source Rules",
        "",
        "| Step13 field | Must reference staged outputs |",
        "|---|---|",
    ]
    for field_name, rules in STEP13_REQUIRED_SOURCE_RULES.items():
        lines.append(f"| {_md_safe(field_name)} | {_md_safe(' + '.join(rules))} |")
    lines.append("")
    return "\n".join(lines)


def _render_scene_environment_specs_md(specs) -> str:
    lines = ["# Step13 Scene Environment Specs", ""]
    if not specs:
        return "\n".join(lines + ["- No valid scene environment specs generated.", ""])

    for spec in specs:
        lines.extend(
            [
                f"## {spec.scene_id}",
                "",
                f"- Scene Tags: {', '.join(spec.scene_type_tags) if spec.scene_type_tags else '-'}",
                f"- Scene Identity: {spec.scene_identity}",
                f"- Morphology: {spec.morphology_profile}",
                f"- Color System: base={spec.color_system.base}; accent={spec.color_system.accent}; contamination={spec.color_system.contamination}",
                f"- Seasonal State: {spec.seasonal_state.phase}",
                f"- Micro Weather: {spec.micro_weather_signature}",
                f"- Surrounding 200m: {spec.surrounding_environment_200m}",
                f"- Sensory Layer: visual={spec.sensory_layer.visual}; audio={spec.sensory_layer.audio}; tactile={spec.sensory_layer.tactile}; odor={spec.sensory_layer.odor}",
                f"- Foreground: {spec.foreground_plan}",
                f"- Midground: {spec.midground_plan}",
                f"- Background: {spec.background_plan}",
                f"- Build Recipe Ratios: practical={spec.set_construction_recipe.practical_set_ratio}, "
                f"location={spec.set_construction_recipe.location_dress_ratio}, digital={spec.set_construction_recipe.digital_extension_ratio}",
                f"- Controllability/Risks Count: {len(spec.controllability_and_risks)}",
                f"- Continuity Rules Count: {len(spec.continuity_rules)}",
                f"- Adaptive Modules Count: {len(spec.adaptive_modules)}",
                f"- Observable Inventory Count: {len(spec.observable_inventory)}",
                "",
                "### Adaptive Modules",
                "",
                "| Module | Why Needed | Observables |",
                "|---|---|---|",
            ]
        )
        for module in spec.adaptive_modules:
            lines.append(
                f"| {_md_safe(module.module_name)} | {_md_safe(module.why_needed)} | {_md_safe(', '.join(module.observables))} |"
            )
        if not spec.adaptive_modules:
            lines.append("| - | - | - |")
        lines.extend(
            [
                "",
                "### Observable Inventory (Top 12)",
                "",
                "| Obs ID | Modality | Zone | Time | Object | Evidence |",
                "|---|---|---|---|---|---|",
            ]
        )
        for item in spec.observable_inventory[:12]:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_safe(item.obs_id),
                        _md_safe(item.modality),
                        _md_safe(item.location_zone),
                        _md_safe(item.time_slice),
                        _md_safe(item.object_name),
                        _md_safe(item.evidence),
                    ]
                )
                + " |"
            )
        if not spec.observable_inventory:
            lines.append("| - | - | - | - | - | - |")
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


def _load_step12_trace(path: Path) -> Step12Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    sidecar_step11 = path.parent.parent / "step11" / "03_trace.json"
    if sidecar_step11.exists():
        step11_bundle = _load_step11_trace(sidecar_step11)
    else:
        step11_bundle = _load_step11_trace(path)
    step12_cards = [Step12SceneSkeletonCard(**x) for x in (data.get("step12_scene_skeleton_cards") or [])]
    step12_check_raw = data.get("step12_self_check") or data.get("self_check") or {}
    if not isinstance(step12_check_raw, dict) or not step12_check_raw:
        step12_check_raw = {
            "has_multi_scene_coverage": bool(step12_cards),
            "has_required_card_fields": False,
            "has_three_step_actions": False,
            "has_hard_choices": False,
            "has_result_cost_hook": False,
            "has_source_refs_per_key_field": False,
            "has_cross_step_anchoring": False,
            "passed": False,
            "notes": ["step12 self_check missing in step12 trace."],
            "retry_suggestions": ["Regenerate Step12 before loading Step13."],
        }
    return Step12Bundle(
        **step11_bundle.__dict__,
        step12_scene_skeleton_cards=step12_cards,
        step12_self_check=Step12SelfCheck(**step12_check_raw),
    )


def _run_step12_from_step11_bundle(bundle: Step11Bundle, *, max_retries: int) -> Step12Bundle:
    pipeline = Stage12SceneSkeletonPipeline()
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = _unique_strings(list(artifacts.self_check.retry_suggestions))

    return Step12Bundle(
        **bundle.__dict__,
        step12_scene_skeleton_cards=list(artifacts.step12_scene_skeleton_cards),
        step12_self_check=artifacts.self_check,
    )


def _validate_step12_bundle(bundle: Step12Bundle) -> None:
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
    if missing:
        raise SystemExit("step13 inputs missing required fields: " + ", ".join(missing) + ".")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 13 scene environment system and write artifacts.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step12 trace.")
    parser.add_argument("--step8-trace", type=str, default=None, help="Path to Step8 trace (09_trace.json).")
    parser.add_argument("--step9-trace", type=str, default=None, help="Path to Step9 trace (06_trace.json).")
    parser.add_argument("--step10-trace", type=str, default=None, help="Path to Step10 trace (04_trace.json).")
    parser.add_argument("--step11-trace", type=str, default=None, help="Path to Step11 trace (03_trace.json).")
    parser.add_argument("--step12-trace", type=str, default=None, help="Path to Step12 trace (03_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step13")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--step12-max-retries", type=int, default=2)
    parser.add_argument("--step11-max-retries", type=int, default=2)
    parser.add_argument("--step10-max-retries", type=int, default=1)
    parser.add_argument("--step9-max-retries", type=int, default=1)
    parser.add_argument(
        "--step11-worker-max-concurrency",
        type=int,
        default=None,
        help="Override Step11 character worker concurrency when Step13 needs to auto-run Step11.",
    )
    parser.add_argument(
        "--step11-module-batch-size",
        type=int,
        default=None,
        help="Optional Step11 module batch size when Step13 needs to auto-run Step11.",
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
    bundle: Optional[Step12Bundle] = None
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
        bundle = _run_step12_from_step11_bundle(step11_bundle, max_retries=args.step12_max_retries)
    else:
        if args.step12_trace:
            p12 = Path(args.step12_trace).expanduser().resolve()
            if not p12.exists():
                raise SystemExit(f"Step12 trace not found: {p12}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p12)
            bundle = _load_step12_trace(p12)
        else:
            latest12 = _find_latest_trace(Path("tmp/step12"), "03_trace.json")
            if latest12 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest12)
                bundle = _load_step12_trace(latest12)

        if bundle is None:
            step11_bundle: Optional[Step11Bundle] = None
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
                                    "No Step12/Step11/Step10/Step9/Step8 trace found. Provide user_input or --step12-trace."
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
            bundle = _run_step12_from_step11_bundle(step11_bundle, max_retries=args.step12_max_retries)

    _validate_step12_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step13",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage13SceneEnvironmentPipeline()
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
    out_specs = run_dir / "01_scene_environment_specs.md"
    out_check = run_dir / "02_self_check.json"
    out_trace = run_dir / "03_trace.json"
    out_retry = run_dir / "04_retry_report.json"

    _write_text(out_map, _render_stage_artifact_map_md(bundle))
    _write_text(out_specs, _render_scene_environment_specs_md(artifacts.step13_scene_environment_specs))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_map, out_specs, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
