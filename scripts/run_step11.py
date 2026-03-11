"""
Run Stage 11 character-generation specs and write artifacts to `tmp/`.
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
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterGenerationSpec,
    CharacterMatrixRole,
    ClimaxStructureConfirmation,
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureCurvePlan,
    EmotionTemperatureEntry,
    ExpressionConsistencyReport,
    GlobalExpressionRules,
    HighPressureLoadFixEntry,
    InfoMisalignmentDesignEntry,
    InformationKIP,
    InformationReleaseRow,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    KIPQuestionMapRow,
    MisleadOverturnRow,
    PeakAlignmentReport,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    RetreatEmotionSyncEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    SegmentExpressionStrategyRow,
    Step10PressureSelfCheck,
    Step10PressureTestReport,
    Step10SelfCheck,
)
from src.script_generator import CharacterSpecBuilder, Stage10SceneWritingPipeline, Stage11CharacterGenerationPipeline
from src.script_generator.stage11_character_generation import (
    resolve_step11_module_batch_size,
    resolve_step11_worker_max_concurrency,
)

from run_step10 import (
    Step9Bundle,
    _find_latest_trace,
    _load_step8_trace,
    _load_step9_trace,
    _run_step9_from_step8_bundle,
    _run_until_step8_from_input,
    _validate_step9_bundle,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step10Bundle(Step9Bundle):
    scene_skeleton_cards: List[SceneSkeletonCard]
    chain_check_report: Optional[SceneSkeletonChainReport]
    pressure_test_report: Optional[Step10PressureTestReport]
    step10_self_check: Step10SelfCheck
    pressure_self_check: Step10PressureSelfCheck


def _unique_strings(values: Iterable[str]) -> List[str]:
    seen: Dict[str, bool] = {}
    result: List[str] = []
    for raw in values:
        value = str(raw or "").strip()
        if not value or value in seen:
            continue
        seen[value] = True
        result.append(value)
    return result


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_character_specs_md(specs: List[CharacterGenerationSpec]) -> str:
    lines = ["# Step11 Character Specs", ""]
    if not specs:
        return "\n".join(lines + ["- No valid character specs generated.", ""])

    for spec in specs:
        lines.extend(
            [
                f"## {spec.character_id} {spec.entity_name}",
                "",
                f"- Entity Type: {spec.entity_type}",
                f"- Profile Mode: {spec.profile_mode.value}",
                f"- Identity Summary: {spec.identity_summary}",
                f"- Step Anchors: {', '.join(spec.anchor_from_steps) if spec.anchor_from_steps else '-'}",
                "",
                "| Module | Objective | Executable Detail Count | Observable Layer |",
                "|---|---|---|---|",
            ]
        )
        for module in spec.modules:
            observable_count = (
                len(module.observable_visual)
                + len(module.observable_audio)
                + len(module.observable_interaction)
            )
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md_safe(f"{module.module_code} {module.module_title}"),
                        _md_safe(module.objective),
                        _md_safe(str(len(module.executable_details))),
                        _md_safe(str(observable_count)),
                    ]
                )
                + " |"
            )
        lines.append("")
        if spec.production_handoff:
            lines.append("### Production Handoff")
            lines.extend([f"- {x}" for x in spec.production_handoff])
            lines.append("")
        if spec.risk_notes:
            lines.append("### Risk Notes")
            lines.extend([f"- {x}" for x in spec.risk_notes])
            lines.append("")
    return "\n".join(lines)


def _module_file_name(module_code: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in str(module_code or "module"))
    if not safe:
        safe = "module"
    return f"{safe}.md"


def _write_character_packages(root: Path, specs: List[CharacterGenerationSpec]) -> dict:
    index: dict = {"characters": []}
    for spec in specs:
        role_dir = root / spec.character_id
        role_dir.mkdir(parents=True, exist_ok=True)

        files: List[str] = []
        for module in spec.modules:
            module_path = role_dir / _module_file_name(module.module_code)
            content_lines = [
                f"# {module.module_code} {module.module_title}",
                "",
                f"- Objective: {module.objective}",
                f"- Source Refs: {', '.join(module.source_refs) if module.source_refs else '-'}",
                "",
                "## Executable Details",
            ]
            content_lines.extend([f"- {x}" for x in module.executable_details] or ["- None"])
            content_lines.extend(["", "## Observable Visual"])
            content_lines.extend([f"- {x}" for x in module.observable_visual] or ["- None"])
            content_lines.extend(["", "## Observable Audio"])
            content_lines.extend([f"- {x}" for x in module.observable_audio] or ["- None"])
            content_lines.extend(["", "## Observable Interaction"])
            content_lines.extend([f"- {x}" for x in module.observable_interaction] or ["- None"])
            content_lines.extend(["", "## Continuity Rules"])
            content_lines.extend([f"- {x}" for x in module.continuity_rules] or ["- None"])
            _write_text(module_path, "\n".join(content_lines) + "\n")
            files.append(str(module_path))

        index["characters"].append(
            {
                "character_id": spec.character_id,
                "entity_name": spec.entity_name,
                "profile_mode": spec.profile_mode.value,
                "module_count": len(spec.modules),
                "files": files,
            }
        )
    return index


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


def _load_step10_trace(path: Path) -> Step10Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    base = _load_step9_trace(path)

    chain_raw = data.get("chain_check_report")
    pressure_raw = data.get("pressure_test_report")

    return Step10Bundle(
        **base.__dict__,
        scene_skeleton_cards=[SceneSkeletonCard(**x) for x in (data.get("scene_skeleton_cards") or [])],
        chain_check_report=SceneSkeletonChainReport(**chain_raw) if isinstance(chain_raw, dict) else None,
        pressure_test_report=Step10PressureTestReport(**pressure_raw) if isinstance(pressure_raw, dict) else None,
        step10_self_check=Step10SelfCheck(**(data.get("self_check") or {})),
        pressure_self_check=Step10PressureSelfCheck(**(data.get("pressure_self_check") or {})),
    )


def _run_step10_from_step9_bundle(bundle: Step9Bundle, *, max_retries: int) -> Step10Bundle:
    pipeline = Stage10SceneWritingPipeline()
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
            revision_notes=revision_notes,
        )

        combined_passed = bool(artifacts.self_check.passed and artifacts.pressure_self_check.passed)
        if combined_passed:
            break
        revision_notes = _unique_strings(
            list(artifacts.self_check.retry_suggestions) + list(artifacts.pressure_self_check.retry_suggestions)
        )

    return Step10Bundle(
        **bundle.__dict__,
        scene_skeleton_cards=list(artifacts.scene_skeleton_cards),
        chain_check_report=artifacts.chain_check_report,
        pressure_test_report=artifacts.pressure_test_report,
        step10_self_check=artifacts.self_check,
        pressure_self_check=artifacts.pressure_self_check,
    )


def _validate_step10_bundle(bundle: Step10Bundle) -> None:
    missing: List[str] = []
    if not bundle.character_matrix:
        missing.append("character_matrix")
    if not bundle.scenes:
        missing.append("scenes")
    if not bundle.main_chain:
        missing.append("main_chain")
    if not bundle.intensity_rows:
        missing.append("intensity_rows")
    if not bundle.information_release_table:
        missing.append("information_release_table")
    if not bundle.emotion_rows:
        missing.append("emotion_rows")
    if not bundle.scene_expression_sheets:
        missing.append("scene_expression_sheets")
    if not bundle.scene_skeleton_cards:
        missing.append("scene_skeleton_cards")
    if missing:
        raise SystemExit("step11 inputs missing required fields: " + ", ".join(missing) + ".")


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
        "self_check": artifacts.self_check.model_dump(mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 11 character-generation specs and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step10 trace.")
    parser.add_argument("--step8-trace", type=str, default=None, help="Path to Step8 trace (09_trace.json).")
    parser.add_argument("--step9-trace", type=str, default=None, help="Path to Step9 trace (06_trace.json).")
    parser.add_argument("--step10-trace", type=str, default=None, help="Path to Step10 trace (04_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step11")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--step9-max-retries", type=int, default=1)
    parser.add_argument("--step10-max-retries", type=int, default=1)
    parser.add_argument(
        "--step11-worker-max-concurrency",
        type=int,
        default=None,
        help="Override Step11 character worker concurrency. Falls back to config runtime.step11.worker_max_concurrency.",
    )
    parser.add_argument(
        "--step11-module-batch-size",
        type=int,
        default=None,
        help="Optional Step11 module batch size. 0 disables role-internal batch splitting.",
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
    worker_max_concurrency = resolve_step11_worker_max_concurrency(args.step11_worker_max_concurrency)
    module_batch_size = resolve_step11_module_batch_size(args.step11_module_batch_size)

    user_input = (args.user_input or "").strip()
    bundle: Optional[Step10Bundle] = None
    tmp_id_hint = None

    if user_input:
        step8_bundle = _run_until_step8_from_input(user_input, args)
        step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
        _validate_step9_bundle(step9_bundle)
        bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)
    else:
        if args.step10_trace:
            p10 = Path(args.step10_trace).expanduser().resolve()
            if not p10.exists():
                raise SystemExit(f"Step10 trace not found: {p10}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p10)
            bundle = _load_step10_trace(p10)
        else:
            latest10 = _find_latest_trace(Path("tmp/step10"), "04_trace.json")
            if latest10 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest10)
                bundle = _load_step10_trace(latest10)

        if bundle is None:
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
                            "No Step10/Step9/Step8 trace found. Provide user_input or --step10-trace."
                        )
                    tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest8)
                    step8_bundle = _load_step8_trace(latest8)
                step9_bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)

            _validate_step9_bundle(step9_bundle)
            bundle = _run_step10_from_step9_bundle(step9_bundle, max_retries=args.step10_max_retries)

    _validate_step10_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step11",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage11CharacterGenerationPipeline(
        builder=CharacterSpecBuilder(
            worker_max_concurrency=worker_max_concurrency,
            module_batch_size=module_batch_size,
        )
    )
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
        revision_notes = list(check.retry_suggestions)

    out_specs = run_dir / "01_character_specs.md"
    out_check = run_dir / "02_self_check.json"
    out_trace = run_dir / "03_trace.json"
    out_retry = run_dir / "04_retry_report.json"
    out_index = run_dir / "05_character_packages_index.json"

    _write_text(out_specs, _render_character_specs_md(artifacts.character_specs))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))
    package_index = _write_character_packages(run_dir / "character_packages", artifacts.character_specs)
    _write_text(out_index, json.dumps(package_index, ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_specs, out_check, out_trace, out_retry, out_index])


if __name__ == "__main__":
    main()
