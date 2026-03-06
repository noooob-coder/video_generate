"""
Run Stage 9 expression-system definition and write artifacts to `tmp/`.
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

from src.models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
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
    SegmentExpressionStrategyRow,
    SublineReflow,
    ThemeCouplingNote,
)
from src.script_generator import Stage8CouplingCalibrationPipeline, Stage9ExpressionSystemPipeline

from run_step8 import (
    Step7Bundle,
    _find_latest_trace,
    _load_step1_trace,
    _load_step2_trace,
    _load_step3_trace,
    _load_step4_trace,
    _load_step5_trace,
    _load_step6_trace,
    _load_step7_trace,
    _merge_step5_outputs,
    _run_step6_from_step5_bundle,
    _run_step7_from_step6_bundle,
    _run_until_step7_from_input,
    _step5_bundle_from_tuple,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step8Bundle(Step7Bundle):
    scene_overview_matrix: List[SceneOverviewMatrixRow]
    peak_alignment_report: Optional[PeakAlignmentReport]
    high_pressure_load_fixes: List[HighPressureLoadFixEntry]
    retreat_emotion_sync_records: List[RetreatEmotionSyncEntry]
    info_misalignment_design: List[InfoMisalignmentDesignEntry]
    theme_coupling_notes: List[ThemeCouplingNote]
    climax_structure_confirmation: Optional[ClimaxStructureConfirmation]


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_global_rules_md(rules: Optional[GlobalExpressionRules]) -> str:
    lines = ["# Step9《全局表达规则》", ""]
    if rules is None:
        return "\n".join(lines + ["- 未生成有效全局表达规则。", ""])
    lines.extend(
        [
            f"- 主导曲线：{rules.lead_type.value}",
            f"- 主导体验句：{rules.lead_statement}",
            f"- 优先级栈：{' > '.join(rules.expression_priority_stack)}",
            f"- 总规则：{rules.priority_enforcement_rule}",
            f"- 信息载体策略：{rules.information_carrier_strategy}",
            f"- 主题呈现策略：{rules.theme_presentation_strategy}",
            f"- 直接命题允许边界：{rules.direct_proposition_allowance}",
            "",
            "## 情绪语法",
        ]
    )
    lines.extend([f"- {x}" for x in rules.emotion_syntax_rules])
    lines.append("")
    return "\n".join(lines)


def _render_segments_md(rows: List[SegmentExpressionStrategyRow]) -> str:
    lines = [
        "# Step9《分段表达策略》",
        "",
        "| 段落 | 场景 | 观众任务 | 期待问题 | 表达配比 | 情绪方式 | 节奏 | 禁忌 | 母题动作 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(f"{row.segment_id}:{row.segment_name}"),
                    _md_safe(", ".join(row.scene_ids) if row.scene_ids else "-"),
                    _md_safe(row.audience_task),
                    _md_safe(row.expectation_question),
                    _md_safe(row.expression_mix),
                    _md_safe(row.emotional_mode),
                    _md_safe(row.pacing_mode),
                    _md_safe(" / ".join(row.taboo_list) if row.taboo_list else "-"),
                    _md_safe(" / ".join(row.signature_actions_or_motifs) if row.signature_actions_or_motifs else "-"),
                ]
            )
            + " |"
        )
    if len(lines) == 4:
        lines.append("| - | - | - | - | - | - | - | - | - |")
    lines.append("")
    return "\n".join(lines)


def _render_scene_sheets_md(rows: List[SceneExpressionSheetRow]) -> str:
    lines = [
        "# Step9《逐场表达说明书》",
        "",
        "| 场景 | 观众目标 | 离场感受 | 下一期待 | 信息载体 | 情绪执行手段 | 权力语法 | 行动骨架 | 留白点 | 结束钩子 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(row.audience_experience_goal),
                    _md_safe(row.leave_feeling),
                    _md_safe(row.next_expectation),
                    _md_safe(f"{row.information_carrier}（{row.kip_reference}）"),
                    _md_safe(" / ".join(row.emotion_execution_methods)),
                    _md_safe(row.power_visibility_grammar),
                    _md_safe(f"{row.action_probe} / {row.action_escalation} / {row.action_point_of_no_return}"),
                    _md_safe(row.silence_point),
                    _md_safe(row.scene_end_hook),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_consistency_report_md(report: Optional[ExpressionConsistencyReport]) -> str:
    lines = ["# Step9《表达一致性自检报告》", ""]
    if report is None:
        return "\n".join(lines + ["- 未生成有效一致性报告。", ""])
    lines.extend(["## 载体一致性", report.carrier_consistency_note, "", "## 情绪节奏", report.emotion_rhythm_note, "", "## 主题隐蔽性", report.theme_subtlety_note, "", "## 关键风险"])
    lines.extend([f"- {x}" for x in report.key_risks] if report.key_risks else ["- 无"])
    lines.extend(["", "## 修正动作"])
    lines.extend([f"- {x}" for x in report.fix_actions] if report.fix_actions else ["- 无"])
    lines.append("")
    return "\n".join(lines)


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


def _load_step8_trace(path: Path) -> Step8Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    peak_raw = data.get("peak_alignment_report")
    climax_raw = data.get("climax_structure_confirmation")
    return Step8Bundle(
        user_input=str(data.get("user_input", "")).strip(),
        analysis=InspirationAnalysis(**data["analysis"]),
        card=PhilosophicalPropositionCard(**data["card"]),
        conflict_matrix=ConflictRealitySliceMatrix(**data.get("conflict_matrix", data.get("matrix", {}))),
        character_matrix=[CharacterMatrixRole(**x) for x in (data.get("character_matrix") or [])],
        dependency_arrows=[DependencyArrow(**x) for x in (data.get("dependency_arrows") or [])],
        axes=[SceneConflictAxis(**x) for x in (data.get("axes") or [])],
        scenes=[SceneMatrixRow(**x) for x in (data.get("scenes") or [])],
        causal_cards=[SceneCausalCard(**x) for x in (data.get("causal_cards") or [])],
        hooks=[SceneConsequenceHook(**x) for x in (data.get("hooks") or [])],
        candidate_edges=[CausalEdge(**x) for x in (data.get("candidate_edges") or [])],
        weak_edges=[CausalEdge(**x) for x in (data.get("weak_edges") or [])],
        main_chain=[str(x) for x in (data.get("main_chain") or []) if str(x).strip()],
        subline_reflows=[SublineReflow(**x) for x in (data.get("subline_reflows") or [])],
        node_table=CausalChainNodeTable(**(data.get("node_table") or {})),
        intensity_rows=[SceneIntensityScore(**x) for x in (data.get("intensity_rows") or [])],
        retreat_map=[RetreatContractionEntry(**x) for x in (data.get("retreat_map") or [])],
        irreversible_nodes=[IrreversibleNodeEntry(**x) for x in (data.get("irreversible_nodes") or [])],
        rhythm_plan=PressureRhythmPlan(**(data.get("rhythm_plan") or {})),
        amplifier_log=[AmplifierUsageEntry(**x) for x in (data.get("amplifier_log") or [])],
        emotion_map=[EmotionTemperatureEntry(**x) for x in (data.get("emotion_map") or [])],
        cognitive_objects=[CognitiveObjectEntry(**x) for x in (data.get("cognitive_objects") or [])],
        kips=[InformationKIP(**x) for x in (data.get("kips") or [])],
        kip_question_map=[KIPQuestionMapRow(**x) for x in (data.get("kip_question_map") or [])],
        information_release_table=[InformationReleaseRow(**x) for x in (data.get("information_release_table") or [])],
        mislead_overturn_map=[MisleadOverturnRow(**x) for x in (data.get("mislead_overturn_map") or [])],
        emotion_rows=[SceneEmotionTemperatureRow(**x) for x in (data.get("emotion_rows") or [])],
        curve_plan=EmotionTemperatureCurvePlan(**(data.get("curve_plan") or {})),
        scene_overview_matrix=[SceneOverviewMatrixRow(**x) for x in (data.get("scene_overview_matrix") or [])],
        peak_alignment_report=PeakAlignmentReport(**peak_raw) if isinstance(peak_raw, dict) else None,
        high_pressure_load_fixes=[HighPressureLoadFixEntry(**x) for x in (data.get("high_pressure_load_fixes") or [])],
        retreat_emotion_sync_records=[RetreatEmotionSyncEntry(**x) for x in (data.get("retreat_emotion_sync_records") or [])],
        info_misalignment_design=[InfoMisalignmentDesignEntry(**x) for x in (data.get("info_misalignment_design") or [])],
        theme_coupling_notes=[ThemeCouplingNote(**x) for x in (data.get("theme_coupling_notes") or [])],
        climax_structure_confirmation=ClimaxStructureConfirmation(**climax_raw) if isinstance(climax_raw, dict) else None,
    )


def _run_step8_from_step7_bundle(bundle: Step7Bundle, *, max_retries: int) -> Step8Bundle:
    pipeline = Stage8CouplingCalibrationPipeline()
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = list(artifacts.self_check.retry_suggestions)
    return Step8Bundle(
        user_input=artifacts.user_input,
        analysis=artifacts.analysis,
        card=artifacts.card,
        conflict_matrix=artifacts.conflict_matrix,
        character_matrix=list(artifacts.character_matrix),
        dependency_arrows=list(artifacts.dependency_arrows),
        axes=list(artifacts.axes),
        scenes=list(artifacts.scenes),
        causal_cards=list(artifacts.causal_cards),
        hooks=list(artifacts.hooks),
        candidate_edges=list(artifacts.candidate_edges),
        weak_edges=list(artifacts.weak_edges),
        main_chain=list(artifacts.main_chain),
        subline_reflows=list(artifacts.subline_reflows),
        node_table=artifacts.node_table,
        intensity_rows=list(artifacts.intensity_rows),
        retreat_map=list(artifacts.retreat_map),
        irreversible_nodes=list(artifacts.irreversible_nodes),
        rhythm_plan=artifacts.rhythm_plan,
        amplifier_log=list(artifacts.amplifier_log),
        emotion_map=list(artifacts.emotion_map),
        cognitive_objects=list(artifacts.cognitive_objects),
        kips=list(artifacts.kips),
        kip_question_map=list(artifacts.kip_question_map),
        information_release_table=list(artifacts.information_release_table),
        mislead_overturn_map=list(artifacts.mislead_overturn_map),
        emotion_rows=list(artifacts.emotion_rows),
        curve_plan=artifacts.curve_plan,
        scene_overview_matrix=list(artifacts.scene_overview_matrix),
        peak_alignment_report=artifacts.peak_alignment_report,
        high_pressure_load_fixes=list(artifacts.high_pressure_load_fixes),
        retreat_emotion_sync_records=list(artifacts.retreat_emotion_sync_records),
        info_misalignment_design=list(artifacts.info_misalignment_design),
        theme_coupling_notes=list(artifacts.theme_coupling_notes),
        climax_structure_confirmation=artifacts.climax_structure_confirmation,
    )


def _run_until_step8_from_input(user_input: str, args) -> Step8Bundle:
    step7_bundle = _run_until_step7_from_input(
        user_input,
        seed_top_files=args.seed_top_files,
        retrieve_top_files=args.retrieve_top_files,
        containers_n=args.containers_n,
        slot_min=args.slot_min,
        slot_max=args.slot_max,
        step2_max_retries=args.step2_max_retries,
        axes_min=args.axes_min,
        axes_max=args.axes_max,
        scenes_min=args.scenes_min,
        scenes_max=args.scenes_max,
        step3_max_retries=args.step3_max_retries,
        step4_max_retries=args.step4_max_retries,
        step5_max_retries=args.step5_max_retries,
        step6_max_retries=args.step6_max_retries,
        step7_max_retries=args.step7_max_retries,
    )
    return _run_step8_from_step7_bundle(step7_bundle, max_retries=args.step8_max_retries)


def _validate_step8_bundle(bundle: Step8Bundle) -> None:
    missing: List[str] = []
    if not bundle.scene_overview_matrix:
        missing.append("scene_overview_matrix")
    if bundle.peak_alignment_report is None:
        missing.append("peak_alignment_report")
    if not bundle.theme_coupling_notes:
        missing.append("theme_coupling_notes")
    if bundle.climax_structure_confirmation is None:
        missing.append("climax_structure_confirmation")
    if not bundle.scenes:
        missing.append("scenes")
    if not bundle.main_chain:
        missing.append("main_chain")
    if not bundle.information_release_table:
        missing.append("information_release_table")
    if not bundle.emotion_rows:
        missing.append("emotion_rows")
    if missing:
        raise SystemExit("step8 inputs missing required fields: " + ", ".join(missing) + ".")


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
        "peak_alignment_report": artifacts.peak_alignment_report.model_dump(mode="json") if artifacts.peak_alignment_report else None,
        "high_pressure_load_fixes": [x.model_dump(mode="json") for x in artifacts.high_pressure_load_fixes],
        "retreat_emotion_sync_records": [x.model_dump(mode="json") for x in artifacts.retreat_emotion_sync_records],
        "info_misalignment_design": [x.model_dump(mode="json") for x in artifacts.info_misalignment_design],
        "theme_coupling_notes": [x.model_dump(mode="json") for x in artifacts.theme_coupling_notes],
        "climax_structure_confirmation": artifacts.climax_structure_confirmation.model_dump(mode="json") if artifacts.climax_structure_confirmation else None,
        "global_expression_rules": artifacts.global_expression_rules.model_dump(mode="json") if artifacts.global_expression_rules else None,
        "segment_expression_strategies": [x.model_dump(mode="json") for x in artifacts.segment_expression_strategies],
        "scene_expression_sheets": [x.model_dump(mode="json") for x in artifacts.scene_expression_sheets],
        "consistency_report": artifacts.consistency_report.model_dump(mode="json") if artifacts.consistency_report else None,
        "self_check": artifacts.self_check.model_dump(mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 9 expression-system definition and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step8 trace.")
    parser.add_argument("--step1-trace", type=str, default=None)
    parser.add_argument("--step2-trace", type=str, default=None)
    parser.add_argument("--step3-trace", type=str, default=None)
    parser.add_argument("--step4-trace", type=str, default=None)
    parser.add_argument("--step5-trace", type=str, default=None)
    parser.add_argument("--step6-trace", type=str, default=None)
    parser.add_argument("--step7-trace", type=str, default=None)
    parser.add_argument("--step8-trace", type=str, default=None)
    parser.add_argument("--out-root", type=str, default="tmp/step9")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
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
    bundle: Optional[Step8Bundle] = None
    tmp_id_hint = None

    if user_input:
        bundle = _run_until_step8_from_input(user_input, args)
    else:
        p1 = Path(args.step1_trace).resolve() if args.step1_trace else None
        p2 = Path(args.step2_trace).resolve() if args.step2_trace else None
        p3 = Path(args.step3_trace).resolve() if args.step3_trace else None
        p4 = Path(args.step4_trace).resolve() if args.step4_trace else None
        p5 = Path(args.step5_trace).resolve() if args.step5_trace else None
        p6 = Path(args.step6_trace).resolve() if args.step6_trace else None
        p7 = Path(args.step7_trace).resolve() if args.step7_trace else None

        for p in [p1, p2, p3, p4, p5, p6, p7]:
            if p is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p)

        step1_payload = _load_step1_trace(p1) if p1 else None
        step2_payload = _load_step2_trace(p2) if p2 else None
        step3_payload = _load_step3_trace(p3) if p3 else None
        step4_payload = _load_step4_trace(p4) if p4 else None
        step5_payload = _load_step5_trace(p5) if p5 else None
        step6_payload = _load_step6_trace(p6) if p6 else None
        step7_payload = _load_step7_trace(p7) if p7 else None

        if args.step8_trace:
            p8 = Path(args.step8_trace).resolve()
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p8)
            bundle = _load_step8_trace(p8)
        else:
            latest8 = _find_latest_trace(Path("tmp/step8"), "09_trace.json")
            if latest8 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest8)
                bundle = _load_step8_trace(latest8)

        if bundle is None:
            if step7_payload is None:
                latest7 = _find_latest_trace(Path("tmp/step7"), "07_trace.json")
                if latest7 is not None:
                    tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest7)
                    step7_payload = _load_step7_trace(latest7)
            if step7_payload is None:
                if step6_payload is None:
                    if step5_payload is None:
                        latest5 = _find_latest_trace(Path("tmp/step5"), "09_trace.json")
                        if latest5 is None:
                            raise SystemExit("No Step8/Step7/Step6/Step5 trace found. Provide user_input or --step8-trace.")
                        tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest5)
                        step5_payload = _load_step5_trace(latest5)
                    merged_step5 = _merge_step5_outputs(
                        step1_payload=step1_payload,
                        step2_payload=step2_payload,
                        step3_payload=step3_payload,
                        step4_payload=step4_payload,
                        step5_payload=step5_payload,
                    )
                    step5_bundle = _step5_bundle_from_tuple(merged_step5)
                    step6_payload = _run_step6_from_step5_bundle(step5_bundle, max_retries=args.step6_max_retries)
                step7_payload = _run_step7_from_step6_bundle(step6_payload, max_retries=args.step7_max_retries)
            bundle = _run_step8_from_step7_bundle(step7_payload, max_retries=args.step8_max_retries)

    _validate_step8_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step9",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage9ExpressionSystemPipeline()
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
            revision_notes=revision_notes,
        )
        check = artifacts.self_check
        attempt_records.append({"attempt": attempt + 1, "passed": check.passed, "notes": list(check.notes), "retry_suggestions": list(check.retry_suggestions)})
        if check.passed:
            break
        revision_notes = list(check.retry_suggestions)

    out_global = run_dir / "01_global_expression_rules.md"
    out_segments = run_dir / "02_segment_expression_strategies.md"
    out_sheets = run_dir / "03_scene_expression_sheets.md"
    out_consistency = run_dir / "04_consistency_report.md"
    out_check = run_dir / "05_self_check.json"
    out_trace = run_dir / "06_trace.json"
    out_retry = run_dir / "07_retry_report.json"

    _write_text(out_global, _render_global_rules_md(artifacts.global_expression_rules))
    _write_text(out_segments, _render_segments_md(artifacts.segment_expression_strategies))
    _write_text(out_sheets, _render_scene_sheets_md(artifacts.scene_expression_sheets))
    _write_text(out_consistency, _render_consistency_report_md(artifacts.consistency_report))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_global, out_segments, out_sheets, out_consistency, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
