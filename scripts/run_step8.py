"""
Run Stage 8 coupling calibration and write artifacts to `tmp/`.

Input options:
1) Explicit previous outputs: --step1-trace + ... + --step7-trace
2) Minimal explicit: --step7-trace (must contain all Step1~Step7 fields)
3) Raw user_input (will run Step1 -> ... -> Step8)
4) Auto-load latest Step7 trace if no user_input provided

Outputs (per run):
- 01_scene_overview_matrix.md
- 02_peak_alignment_report.md
- 03_high_pressure_load_fixes.md
- 04_retreat_emotion_sync.md
- 05_info_misalignment_design.md
- 06_theme_coupling_notes.md
- 07_climax_structure_confirmation.md
- 08_self_check.json
- 09_trace.json
- 10_retry_report.json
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

from src.models import (  # noqa: E402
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
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SublineReflow,
    ThemeCouplingNote,
)
from src.script_generator import (  # noqa: E402
    Stage7EmotionTemperaturePipeline,
    Stage8CouplingCalibrationPipeline,
)

from run_step7 import (  # noqa: E402
    Step6Bundle,
    _find_latest_trace,
    _load_step1_trace,
    _load_step2_trace,
    _load_step3_trace,
    _load_step4_trace,
    _load_step5_trace,
    _load_step6_trace,
    _merge_step5_outputs,
    _run_step6_from_step5_bundle,
    _run_until_step6_from_input,
    _step5_bundle_from_tuple,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step7Bundle(Step6Bundle):
    emotion_rows: List[SceneEmotionTemperatureRow]
    curve_plan: EmotionTemperatureCurvePlan


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_scene_overview_md(rows: List[SceneOverviewMatrixRow]) -> str:
    lines = [
        "# Step8《场景总览矩阵》",
        "",
        "| 场景 | 强度等级 | 退路变化 | 不可逆 | 信息功能(KIP) | 情绪温度 | 情绪方向 | 主题功能 | 是否高潮节点 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(str(row.intensity_level)),
                    _md_safe(row.retreat_change),
                    _md_safe("是" if row.is_irreversible else "否"),
                    _md_safe(row.information_function_kip),
                    _md_safe(str(row.emotion_temperature)),
                    _md_safe(row.emotion_direction.value),
                    _md_safe(row.theme_function),
                    _md_safe("是" if row.is_climax_node else "否"),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_peak_alignment_md(report: Optional[PeakAlignmentReport]) -> str:
    lines = ["# Step8《峰值对齐报告》", ""]
    if report is None:
        lines.append("- 未生成有效峰值对齐报告。")
        lines.append("")
        return "\n".join(lines)

    lines.extend(
        [
            f"- 强度峰值：{report.intensity_peak_scene}",
            f"- 情绪峰值：{report.emotion_peak_scene}",
            f"- 信息揭露峰值：{report.information_reveal_peak_scene}",
            f"- 主题觉醒点：{report.theme_awakening_scene}",
            f"- 是否存在假峰值：{'是' if report.has_fake_peak else '否'}",
            f"- 峰值是否过早：{'是' if report.is_peak_too_early else '否'}",
            "",
            "## 对齐结论",
            report.alignment_summary,
            "",
            "## 校准动作",
        ]
    )
    if report.calibration_actions:
        lines.extend([f"- {x}" for x in report.calibration_actions])
    else:
        lines.append("- 无")
    lines.append("")
    return "\n".join(lines)


def _render_high_pressure_md(rows: List[HighPressureLoadFixEntry]) -> str:
    lines = [
        "# Step8《高压负载修正记录》",
        "",
        "| 场景 | 负载信号 | 负载问题 | 修正动作 |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(' / '.join(row.overload_signals) if row.overload_signals else '-')} | {_md_safe(row.load_issue)} | {_md_safe(row.fix_action)} |"
        )
    if len(lines) == 4:
        lines.append("| - | - | 未识别到高压负载问题 | - |")
    lines.append("")
    return "\n".join(lines)


def _render_retreat_sync_md(rows: List[RetreatEmotionSyncEntry]) -> str:
    lines = [
        "# Step8《退路-情绪同步记录》",
        "",
        "| 场景 | 退路变化 | 情绪响应 | 是否同步 | 修复动作 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(row.retreat_change)} | {_md_safe(row.emotion_response)} | {_md_safe('是' if row.is_synced else '否')} | {_md_safe(row.sync_fix_action)} |"
        )
    if len(lines) == 4:
        lines.append("| - | - | - | - | 未生成 |")
    lines.append("")
    return "\n".join(lines)


def _render_misalignment_md(rows: List[InfoMisalignmentDesignEntry]) -> str:
    lines = [
        "# Step8《信息错位设计说明》",
        "",
        "| 场景 | 错位类型 | 设计说明 | 预期效果 |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(row.misalignment_type)} | {_md_safe(row.design_statement)} | {_md_safe(row.expected_effect)} |"
        )
    if len(lines) == 4:
        lines.append("| - | - | 未生成 | - |")
    lines.append("")
    return "\n".join(lines)


def _render_theme_coupling_md(rows: List[ThemeCouplingNote]) -> str:
    lines = [
        "# Step8《主题耦合说明》",
        "",
        "| 场景 | 价值冲突点 | 表达方式 | 耦合说明 |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(row.theme_conflict_point)} | {_md_safe(row.expression_mode)} | {_md_safe(row.coupling_note)} |"
        )
    if len(lines) == 4:
        lines.append("| - | - | - | 未生成 |")
    lines.append("")
    return "\n".join(lines)


def _render_climax_confirmation_md(report: Optional[ClimaxStructureConfirmation]) -> str:
    lines = ["# Step8《高潮结构确认书》", ""]
    if report is None:
        lines.append("- 未生成有效高潮结构确认书。")
        lines.append("")
        return "\n".join(lines)

    lines.extend(
        [
            f"- 假高潮场景：{report.false_climax_scene}",
            f"- 真高潮场景：{report.true_climax_scene}",
            f"- 是否存在假解决：{'是' if report.has_false_solution else '否'}",
            f"- 结构确认：{'通过' if report.confirmed else '未通过'}",
            "",
            "## 结尾如何重写开头",
            report.closure_rewrite_opening,
            "",
            "## 说明",
            report.confirmation_note,
            "",
        ]
    )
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


def _load_step7_trace(path: Path) -> Step7Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Step7Bundle(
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
    )


def _run_step7_from_step6_bundle(bundle: Step6Bundle, *, max_retries: int) -> Step7Bundle:
    pipeline = Stage7EmotionTemperaturePipeline()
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = list(artifacts.self_check.retry_suggestions)

    return Step7Bundle(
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
    )


def _run_until_step7_from_input(
    user_input: str,
    *,
    seed_top_files: int,
    retrieve_top_files: int,
    containers_n: Optional[int],
    slot_min: int,
    slot_max: int,
    step2_max_retries: int,
    axes_min: int,
    axes_max: int,
    scenes_min: int,
    scenes_max: int,
    step3_max_retries: int,
    step4_max_retries: int,
    step5_max_retries: int,
    step6_max_retries: int,
    step7_max_retries: int,
) -> Step7Bundle:
    step6_bundle = _run_until_step6_from_input(
        user_input,
        seed_top_files=seed_top_files,
        retrieve_top_files=retrieve_top_files,
        containers_n=containers_n,
        slot_min=slot_min,
        slot_max=slot_max,
        step2_max_retries=step2_max_retries,
        axes_min=axes_min,
        axes_max=axes_max,
        scenes_min=scenes_min,
        scenes_max=scenes_max,
        step3_max_retries=step3_max_retries,
        step4_max_retries=step4_max_retries,
        step5_max_retries=step5_max_retries,
        step6_max_retries=step6_max_retries,
    )
    return _run_step7_from_step6_bundle(step6_bundle, max_retries=step7_max_retries)


def _validate_step7_bundle(bundle: Step7Bundle) -> None:
    missing: List[str] = []
    if not bundle.character_matrix:
        missing.append("character_matrix")
    if not bundle.axes:
        missing.append("axes")
    if not bundle.scenes:
        missing.append("scenes")
    if not bundle.main_chain:
        missing.append("main_chain")
    if not bundle.intensity_rows:
        missing.append("intensity_rows")
    if not bundle.kips:
        missing.append("kips")
    if not bundle.information_release_table:
        missing.append("information_release_table")
    if not bundle.emotion_rows:
        missing.append("emotion_rows")
    if not bundle.curve_plan.empathy_peak_scene:
        missing.append("curve_plan.empathy_peak_scene")
    if missing:
        raise SystemExit("step7 inputs missing required fields: " + ", ".join(missing) + ".")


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
        "self_check": artifacts.self_check.model_dump(mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 8 coupling calibration and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step7 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 trace (04_trace.json).")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 trace (06_trace.json).")
    parser.add_argument("--step3-trace", type=str, default=None, help="Path to Step3 trace (04_trace.json).")
    parser.add_argument("--step4-trace", type=str, default=None, help="Path to Step4 trace (09_trace.json).")
    parser.add_argument("--step5-trace", type=str, default=None, help="Path to Step5 trace (09_trace.json).")
    parser.add_argument("--step6-trace", type=str, default=None, help="Path to Step6 trace (07_trace.json).")
    parser.add_argument("--step7-trace", type=str, default=None, help="Path to Step7 trace (07_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step8", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step8 retries when self-check fails.")

    parser.add_argument("--slot-min", type=int, default=6, help="Used only when Step2 is run from input.")
    parser.add_argument("--slot-max", type=int, default=10, help="Used only when Step2 is run from input.")
    parser.add_argument("--step2-max-retries", type=int, default=2, help="Used only when Step2 is run from input.")
    parser.add_argument("--axes-min", type=int, default=6, help="Used only when Step3 is run from input.")
    parser.add_argument("--axes-max", type=int, default=12, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-min", type=int, default=8, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-max", type=int, default=15, help="Used only when Step3 is run from input.")
    parser.add_argument("--step3-max-retries", type=int, default=2, help="Used only when Step3 is run from input.")
    parser.add_argument("--step4-max-retries", type=int, default=2, help="Used only when Step4 is run from input.")
    parser.add_argument("--step5-max-retries", type=int, default=2, help="Used only when Step5 is run from input.")
    parser.add_argument("--step6-max-retries", type=int, default=2, help="Used only when Step6 is run from input.")
    parser.add_argument("--step7-max-retries", type=int, default=2, help="Used only when Step7 is run from input.")
    parser.add_argument("--seed-top-files", type=int, default=8, help="Used only when Step1 is run from input.")
    parser.add_argument("--retrieve-top-files", type=int, default=12, help="Used only when Step1 is run from input.")
    parser.add_argument("--containers-n", type=int, default=None, help="Used only when Step1 is run from input.")
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    bundle: Optional[Step7Bundle] = None
    tmp_id_hint = None

    if user_input:
        bundle = _run_until_step7_from_input(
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
    else:
        step1_payload = None
        step2_payload = None
        step3_payload = None
        step4_payload = None
        step5_payload = None
        step6_payload = None
        step7_payload = None

        if args.step1_trace:
            p1 = Path(args.step1_trace).expanduser().resolve()
            if not p1.exists():
                raise SystemExit(f"Step1 trace not found: {p1}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p1)
            step1_payload = _load_step1_trace(p1)

        if args.step2_trace:
            p2 = Path(args.step2_trace).expanduser().resolve()
            if not p2.exists():
                raise SystemExit(f"Step2 trace not found: {p2}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p2)
            step2_payload = _load_step2_trace(p2)

        if args.step3_trace:
            p3 = Path(args.step3_trace).expanduser().resolve()
            if not p3.exists():
                raise SystemExit(f"Step3 trace not found: {p3}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p3)
            step3_payload = _load_step3_trace(p3)

        if args.step4_trace:
            p4 = Path(args.step4_trace).expanduser().resolve()
            if not p4.exists():
                raise SystemExit(f"Step4 trace not found: {p4}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p4)
            step4_payload = _load_step4_trace(p4)

        if args.step5_trace:
            p5 = Path(args.step5_trace).expanduser().resolve()
            if not p5.exists():
                raise SystemExit(f"Step5 trace not found: {p5}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p5)
            step5_payload = _load_step5_trace(p5)

        if args.step6_trace:
            p6 = Path(args.step6_trace).expanduser().resolve()
            if not p6.exists():
                raise SystemExit(f"Step6 trace not found: {p6}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p6)
            step6_payload = _load_step6_trace(p6)

        if args.step7_trace:
            p7 = Path(args.step7_trace).expanduser().resolve()
            if not p7.exists():
                raise SystemExit(f"Step7 trace not found: {p7}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p7)
            step7_payload = _load_step7_trace(p7)
        else:
            latest7 = _find_latest_trace(Path("tmp/step7"), "07_trace.json")
            if latest7 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest7)
                step7_payload = _load_step7_trace(latest7)

        if step7_payload is None:
            if step6_payload is None:
                if step5_payload is None:
                    latest5 = _find_latest_trace(Path("tmp/step5"), "09_trace.json")
                    if latest5 is None:
                        raise SystemExit("No Step7/Step6/Step5 trace found. Provide user_input or --step7-trace.")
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

        bundle = step7_payload

    _validate_step7_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step8",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage8CouplingCalibrationPipeline()
    max_retries = max(0, int(args.max_retries))
    revision_notes: List[str] = []
    attempt_records: List[dict] = []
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
        print(f"[Step8] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    out_overview = run_dir / "01_scene_overview_matrix.md"
    out_peak = run_dir / "02_peak_alignment_report.md"
    out_load = run_dir / "03_high_pressure_load_fixes.md"
    out_sync = run_dir / "04_retreat_emotion_sync.md"
    out_misalignment = run_dir / "05_info_misalignment_design.md"
    out_theme = run_dir / "06_theme_coupling_notes.md"
    out_climax = run_dir / "07_climax_structure_confirmation.md"
    out_check = run_dir / "08_self_check.json"
    out_trace = run_dir / "09_trace.json"
    out_retry = run_dir / "10_retry_report.json"

    _write_text(out_overview, _render_scene_overview_md(artifacts.scene_overview_matrix))
    _write_text(out_peak, _render_peak_alignment_md(artifacts.peak_alignment_report))
    _write_text(out_load, _render_high_pressure_md(artifacts.high_pressure_load_fixes))
    _write_text(out_sync, _render_retreat_sync_md(artifacts.retreat_emotion_sync_records))
    _write_text(out_misalignment, _render_misalignment_md(artifacts.info_misalignment_design))
    _write_text(out_theme, _render_theme_coupling_md(artifacts.theme_coupling_notes))
    _write_text(out_climax, _render_climax_confirmation_md(artifacts.climax_structure_confirmation))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs(
        [
            out_overview,
            out_peak,
            out_load,
            out_sync,
            out_misalignment,
            out_theme,
            out_climax,
            out_check,
            out_trace,
            out_retry,
        ]
    )


if __name__ == "__main__":
    main()
