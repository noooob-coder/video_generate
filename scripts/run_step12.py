"""
Run Stage 12 strict multi-scene skeleton cards and write artifacts to `tmp/`.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models import (
    CharacterGenerationSpec,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    Step10PressureSelfCheck,
    Step10PressureTestReport,
    Step10SelfCheck,
    Step11SelfCheck,
    Step12SceneSkeletonCard,
)
from src.script_generator import CharacterSpecBuilder, Stage11CharacterGenerationPipeline, Stage12SceneSkeletonPipeline
from src.script_generator.stage11_character_generation import (
    resolve_step11_module_batch_size,
    resolve_step11_worker_max_concurrency,
)
from src.script_generator.stage12_scene_skeleton.builder import REQUIRED_SOURCE_RULES

from run_step11 import (
    Step10Bundle,
    Step9Bundle,
    _find_latest_trace,
    _load_step8_trace,
    _load_step9_trace,
    _load_step10_trace,
    _run_step10_from_step9_bundle,
    _run_step9_from_step8_bundle,
    _run_until_step8_from_input,
    _unique_strings,
    _validate_step10_bundle,
    _validate_step9_bundle,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step11Bundle(Step10Bundle):
    character_specs: List[CharacterGenerationSpec]
    step11_self_check: Step11SelfCheck


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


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
    for p in paths:
        print(f"- {p}")


def _render_stage_artifact_map_md(bundle: Step11Bundle) -> str:
    lines = [
        "# Step12 Stage Artifact Map",
        "",
        "## Step1 Inputs",
        f"- analysis: inspiration_type={bundle.analysis.inspiration_type}, core_value={bundle.analysis.core_value}",
        f"- card: dramatic_question={bundle.card.dramatic_question}",
        f"- conflict_matrix rows={len(bundle.conflict_matrix.rows)}, containers={len(bundle.conflict_matrix.containers)}",
        "",
        "## Step2 Inputs",
        f"- character_matrix rows={len(bundle.character_matrix)}",
        "- fields used: role_code/slot/actionable_goal/desire/fear/antagonist/ally/trigger/escalation_action",
        "",
        "## Step3 Inputs",
        f"- scenes rows={len(bundle.scenes)}",
        "- fields used: participants/scene_goal/deep_choice/cost_a/cost_b/surface_action/power_shift/escalation_level",
        "",
        "## Step4 Inputs",
        f"- hooks rows={len(bundle.hooks)}, main_chain length={len(bundle.main_chain)}",
        "- fields used: world_state_hook/debt_hook/trigger_hook/unresolved_need",
        "",
        "## Step5 Inputs",
        f"- intensity_rows={len(bundle.intensity_rows)}, retreat_map={len(bundle.retreat_map)}",
        "- fields used: combined_score/delta_from_previous/closed_routes/lost_resources/new_constraints",
        "",
        "## Step6 Inputs",
        f"- information_release_table rows={len(bundle.information_release_table)}",
        "- fields used: kip_id/audience_question/release_carrier/post_release_change",
        "",
        "## Step7 Inputs",
        f"- emotion_rows={len(bundle.emotion_rows)}",
        "- fields used: emotion_temperature/emotion_direction/emotion_target/has_reversal/is_buffer",
        "",
        "## Step8 Inputs",
        f"- scene_overview_matrix rows={len(bundle.scene_overview_matrix)}",
        "- fields used: information_function_kip/theme_function/is_climax_node",
        "",
        "## Step9 Inputs",
        f"- scene_expression_sheets rows={len(bundle.scene_expression_sheets)}",
        f"- global_expression_rules exists={'yes' if bundle.global_expression_rules else 'no'}",
        "- fields used: action_probe/action_escalation/action_point_of_no_return/scene_end_hook",
        "",
        "## Step10 Inputs",
        f"- scene_skeleton_cards rows={len(bundle.scene_skeleton_cards)}",
        "- fields used: entry_state/a_goal_irreplaceability/b_goal/3-step actions/key_choice/result/cost/ending_hook",
        "",
        "## Step11 Inputs",
        f"- character_specs rows={len(bundle.character_specs)}",
        f"- step11_self_check.passed={bundle.step11_self_check.passed}",
        "- fields used: character_id/entity_name/identity_summary/anchor_from_steps/modules",
        "",
        "## Step12 Hard Constraints",
        "",
        "| Step12 field | Must reference staged outputs |",
        "|---|---|",
    ]
    for field_name, rules in REQUIRED_SOURCE_RULES.items():
        lines.append(f"| {_md_safe(field_name)} | {_md_safe(' + '.join(rules))} |")
    lines.append("")
    return "\n".join(lines)


def _render_scene_cards_md(cards: List[Step12SceneSkeletonCard]) -> str:
    lines = ["# Step12 Scene Skeleton Cards", ""]
    if not cards:
        return "\n".join(lines + ["- No cards generated.", ""])

    for card in cards:
        lines.extend(
            [
                f"## {card.scene_id} {card.scene_title}",
                "",
                f"- Participants: {', '.join(card.participants) if card.participants else '-'}",
                f"- Entry Point: {card.entry_point}",
                f"- Target/Resistance: {card.target_and_resistance}",
                f"- Actions: {card.action_probe} -> {card.action_escalation} -> {card.action_commit_or_retreat}",
                f"- Hard Choice: {card.key_choice}",
                f"- Option A / Cost A: {card.option_a} / {card.cost_a}",
                f"- Option B / Cost B: {card.option_b} / {card.cost_b}",
                f"- Result: {card.result}",
                f"- Cost: {card.cost}",
                f"- Hook: {card.hook}",
                f"- KIP Marker: {card.kip_marker}",
                f"- Emotion Marker: {card.emotion_marker}",
                f"- Theme Marker: {card.theme_marker}",
                "",
                "| Source Key | Refs |",
                "|---|---|",
            ]
        )
        for key, refs in card.source_refs.items():
            lines.append(f"| {_md_safe(key)} | {_md_safe(', '.join(refs))} |")
        lines.append("")

    return "\n".join(lines)


def _load_step11_trace(path: Path) -> Step11Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    step9 = _load_step9_trace(path)

    chain_raw = data.get("chain_check_report")
    pressure_raw = data.get("pressure_test_report")
    step10_check_raw = data.get("step10_self_check") or data.get("self_check") or {}
    pressure_check_raw = data.get("step10_pressure_self_check") or data.get("pressure_self_check") or {}

    step10_bundle = Step10Bundle(
        **step9.__dict__,
        scene_skeleton_cards=[SceneSkeletonCard(**x) for x in (data.get("scene_skeleton_cards") or [])],
        chain_check_report=SceneSkeletonChainReport(**chain_raw) if isinstance(chain_raw, dict) else None,
        pressure_test_report=Step10PressureTestReport(**pressure_raw) if isinstance(pressure_raw, dict) else None,
        step10_self_check=Step10SelfCheck(**step10_check_raw),
        pressure_self_check=Step10PressureSelfCheck(**pressure_check_raw),
    )

    step11_check_raw = data.get("self_check") or data.get("step11_self_check") or {}
    return Step11Bundle(
        **step10_bundle.__dict__,
        character_specs=[CharacterGenerationSpec(**x) for x in (data.get("character_specs") or [])],
        step11_self_check=Step11SelfCheck(**step11_check_raw),
    )


def _run_step11_from_step10_bundle(
    bundle: Step10Bundle,
    *,
    max_retries: int,
    worker_max_concurrency: Optional[int] = None,
    module_batch_size: Optional[int] = None,
) -> Step11Bundle:
    resolved_worker_max_concurrency = resolve_step11_worker_max_concurrency(worker_max_concurrency)
    resolved_module_batch_size = resolve_step11_module_batch_size(module_batch_size)
    pipeline = Stage11CharacterGenerationPipeline(
        builder=CharacterSpecBuilder(
            worker_max_concurrency=resolved_worker_max_concurrency,
            module_batch_size=resolved_module_batch_size,
        )
    )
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = list(artifacts.self_check.retry_suggestions)

    return Step11Bundle(
        **bundle.__dict__,
        character_specs=list(artifacts.character_specs),
        step11_self_check=artifacts.self_check,
    )


def _validate_step11_bundle(bundle: Step11Bundle) -> None:
    missing: List[str] = []
    if not bundle.character_matrix:
        missing.append("character_matrix")
    if not bundle.scenes:
        missing.append("scenes")
    if not bundle.hooks:
        missing.append("hooks")
    if not bundle.main_chain:
        missing.append("main_chain")
    if not bundle.intensity_rows:
        missing.append("intensity_rows")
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
    if missing:
        raise SystemExit("step12 inputs missing required fields: " + ", ".join(missing) + ".")


def _trace_payload(artifacts) -> dict:
    return {
        "user_input": artifacts.user_input,
        "analysis": artifacts.analysis.model_dump(mode="json"),
        "card": artifacts.card.model_dump(mode="json"),
        "conflict_matrix": artifacts.conflict_matrix.model_dump(mode="json"),
        "character_matrix": [x.model_dump(mode="json") for x in artifacts.character_matrix],
        "dependency_arrows": [x.model_dump(mode="json") for x in artifacts.dependency_arrows],
        "axes": [x.model_dump(mode="json") for x in artifacts.axes],
        "scenes": [x.model_dump(mode="json") for x in artifacts.scenes],
        "causal_cards": [x.model_dump(mode="json") for x in artifacts.causal_cards],
        "hooks": [x.model_dump(mode="json") for x in artifacts.hooks],
        "candidate_edges": [x.model_dump(mode="json") for x in artifacts.candidate_edges],
        "weak_edges": [x.model_dump(mode="json") for x in artifacts.weak_edges],
        "main_chain": list(artifacts.main_chain),
        "subline_reflows": [x.model_dump(mode="json") for x in artifacts.subline_reflows],
        "node_table": artifacts.node_table.model_dump(mode="json"),
        "intensity_rows": [x.model_dump(mode="json") for x in artifacts.intensity_rows],
        "retreat_map": [x.model_dump(mode="json") for x in artifacts.retreat_map],
        "irreversible_nodes": [x.model_dump(mode="json") for x in artifacts.irreversible_nodes],
        "rhythm_plan": artifacts.rhythm_plan.model_dump(mode="json"),
        "amplifier_log": [x.model_dump(mode="json") for x in artifacts.amplifier_log],
        "emotion_map": [x.model_dump(mode="json") for x in artifacts.emotion_map],
        "cognitive_objects": [x.model_dump(mode="json") for x in artifacts.cognitive_objects],
        "kips": [x.model_dump(mode="json") for x in artifacts.kips],
        "kip_question_map": [x.model_dump(mode="json") for x in artifacts.kip_question_map],
        "information_release_table": [x.model_dump(mode="json") for x in artifacts.information_release_table],
        "mislead_overturn_map": [x.model_dump(mode="json") for x in artifacts.mislead_overturn_map],
        "emotion_rows": [x.model_dump(mode="json") for x in artifacts.emotion_rows],
        "curve_plan": artifacts.curve_plan.model_dump(mode="json"),
        "scene_overview_matrix": [x.model_dump(mode="json") for x in artifacts.scene_overview_matrix],
        "peak_alignment_report": artifacts.peak_alignment_report.model_dump(mode="json")
        if artifacts.peak_alignment_report
        else None,
        "high_pressure_load_fixes": [x.model_dump(mode="json") for x in artifacts.high_pressure_load_fixes],
        "retreat_emotion_sync_records": [x.model_dump(mode="json") for x in artifacts.retreat_emotion_sync_records],
        "info_misalignment_design": [x.model_dump(mode="json") for x in artifacts.info_misalignment_design],
        "theme_coupling_notes": [x.model_dump(mode="json") for x in artifacts.theme_coupling_notes],
        "climax_structure_confirmation": artifacts.climax_structure_confirmation.model_dump(mode="json")
        if artifacts.climax_structure_confirmation
        else None,
        "global_expression_rules": artifacts.global_expression_rules.model_dump(mode="json")
        if artifacts.global_expression_rules
        else None,
        "segment_expression_strategies": [x.model_dump(mode="json") for x in artifacts.segment_expression_strategies],
        "scene_expression_sheets": [x.model_dump(mode="json") for x in artifacts.scene_expression_sheets],
        "consistency_report": artifacts.consistency_report.model_dump(mode="json")
        if artifacts.consistency_report
        else None,
        "scene_skeleton_cards": [x.model_dump(mode="json") for x in artifacts.scene_skeleton_cards],
        "chain_check_report": artifacts.chain_check_report.model_dump(mode="json")
        if artifacts.chain_check_report
        else None,
        "pressure_test_report": artifacts.pressure_test_report.model_dump(mode="json")
        if artifacts.pressure_test_report
        else None,
        "step10_self_check": artifacts.step10_self_check.model_dump(mode="json"),
        "step10_pressure_self_check": artifacts.pressure_self_check.model_dump(mode="json"),
        "character_specs": [x.model_dump(mode="json") for x in artifacts.character_specs],
        "step11_self_check": artifacts.step11_self_check.model_dump(mode="json"),
        "step12_scene_skeleton_cards": [x.model_dump(mode="json") for x in artifacts.step12_scene_skeleton_cards],
        "self_check": artifacts.self_check.model_dump(mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 12 strict scene skeleton cards and write artifacts.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step11 trace.")
    parser.add_argument("--step8-trace", type=str, default=None, help="Path to Step8 trace (09_trace.json).")
    parser.add_argument("--step9-trace", type=str, default=None, help="Path to Step9 trace (06_trace.json).")
    parser.add_argument("--step10-trace", type=str, default=None, help="Path to Step10 trace (04_trace.json).")
    parser.add_argument("--step11-trace", type=str, default=None, help="Path to Step11 trace (03_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step12")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--step11-max-retries", type=int, default=2)
    parser.add_argument("--step9-max-retries", type=int, default=1)
    parser.add_argument("--step10-max-retries", type=int, default=1)
    parser.add_argument(
        "--step11-worker-max-concurrency",
        type=int,
        default=None,
        help="Override Step11 character worker concurrency when Step12 needs to auto-run Step11.",
    )
    parser.add_argument(
        "--step11-module-batch-size",
        type=int,
        default=None,
        help="Optional Step11 module batch size when Step12 needs to auto-run Step11.",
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
    bundle: Optional[Step11Bundle] = None
    tmp_id_hint = None

    if user_input:
        step8_bundle = _run_until_step8_from_input(user_input, args)
        step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
        _validate_step9_bundle(step9_bundle)
        step10_bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)
        _validate_step10_bundle(step10_bundle)
        bundle = _run_step11_from_step10_bundle(
            step10_bundle,
            max_retries=args.step11_max_retries,
            worker_max_concurrency=args.step11_worker_max_concurrency,
            module_batch_size=args.step11_module_batch_size,
        )
    else:
        if args.step11_trace:
            p11 = Path(args.step11_trace).expanduser().resolve()
            if not p11.exists():
                raise SystemExit(f"Step11 trace not found: {p11}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p11)
            bundle = _load_step11_trace(p11)
        else:
            latest11 = _find_latest_trace(Path("tmp/step11"), "03_trace.json")
            if latest11 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest11)
                bundle = _load_step11_trace(latest11)

        if bundle is None:
            step10_bundle: Optional[Step10Bundle] = None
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
                step9_bundle: Optional[Step9Bundle] = None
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
                                "No Step11/Step10/Step9/Step8 trace found. Provide user_input or --step11-trace."
                            )
                        tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest8)
                        step8_bundle = _load_step8_trace(latest8)
                    step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
                _validate_step9_bundle(step9_bundle)
                step10_bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)

            _validate_step10_bundle(step10_bundle)
            bundle = _run_step11_from_step10_bundle(
                step10_bundle,
                max_retries=args.step11_max_retries,
                worker_max_concurrency=args.step11_worker_max_concurrency,
                module_batch_size=args.step11_module_batch_size,
            )

    _validate_step11_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step12",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage12SceneSkeletonPipeline()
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
    out_cards = run_dir / "01_scene_skeleton_cards.md"
    out_check = run_dir / "02_self_check.json"
    out_trace = run_dir / "03_trace.json"
    out_retry = run_dir / "04_retry_report.json"

    _write_text(out_map, _render_stage_artifact_map_md(bundle))
    _write_text(out_cards, _render_scene_cards_md(artifacts.step12_scene_skeleton_cards))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_map, out_cards, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
