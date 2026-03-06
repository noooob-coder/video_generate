"""
Run Stage 7 emotion-temperature curve and write artifacts to `tmp/`.

Input options:
1) Explicit previous outputs: --step1-trace + --step2-trace + --step3-trace + --step4-trace + --step5-trace + --step6-trace
2) Minimal explicit: --step6-trace (must contain all Step1~Step6 fields)
3) Raw user_input (will run Step1 -> Step2 -> Step3 -> Step4 -> Step5 -> Step6 -> Step7)
4) Auto-load latest Step6 trace if no user_input provided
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
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureCurvePlan,
    EmotionTemperatureEntry,
    InformationKIP,
    InformationReleaseRow,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    KIPQuestionMapRow,
    MisleadOverturnRow,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SublineReflow,
)
from src.script_generator import (  # noqa: E402
    Stage6InformationReleasePipeline,
    Stage7EmotionTemperaturePipeline,
)

from run_step6 import (  # noqa: E402
    _find_latest_trace,
    _load_step1_trace,
    _load_step2_trace,
    _load_step3_trace,
    _load_step4_trace,
    _load_step5_trace,
    _merge_previous_outputs as _merge_step5_outputs,
    _run_until_step5_from_input,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


@dataclass
class Step5Bundle:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    conflict_matrix: ConflictRealitySliceMatrix
    character_matrix: List[CharacterMatrixRole]
    dependency_arrows: List[DependencyArrow]
    axes: List[SceneConflictAxis]
    scenes: List[SceneMatrixRow]
    causal_cards: List[SceneCausalCard]
    hooks: List[SceneConsequenceHook]
    candidate_edges: List[CausalEdge]
    weak_edges: List[CausalEdge]
    main_chain: List[str]
    subline_reflows: List[SublineReflow]
    node_table: CausalChainNodeTable
    intensity_rows: List[SceneIntensityScore]
    retreat_map: List[RetreatContractionEntry]
    irreversible_nodes: List[IrreversibleNodeEntry]
    rhythm_plan: PressureRhythmPlan
    amplifier_log: List[AmplifierUsageEntry]
    emotion_map: List[EmotionTemperatureEntry]


@dataclass
class Step6Bundle(Step5Bundle):
    cognitive_objects: List[CognitiveObjectEntry]
    kips: List[InformationKIP]
    kip_question_map: List[KIPQuestionMapRow]
    information_release_table: List[InformationReleaseRow]
    mislead_overturn_map: List[MisleadOverturnRow]


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_emotion_table_md(rows: List[SceneEmotionTemperatureRow]) -> str:
    lines = [
        "# Step7《情绪温度表》",
        "",
        "| 场景 | 强度等级 | 情绪温度 | 情绪方向 | 指向对象 | 是否逆转 | 是否缓冲 | 释放程度 | 期待问题 | 是否错位 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(str(row.intensity_level)),
                    _md_safe(str(row.emotion_temperature)),
                    _md_safe(row.emotion_direction.value),
                    _md_safe(row.emotion_target),
                    _md_safe("是" if row.has_reversal else "否"),
                    _md_safe("是" if row.is_buffer else "否"),
                    _md_safe(str(row.release_degree)),
                    _md_safe(row.audience_expectation_question),
                    _md_safe("是" if row.has_emotion_misalignment else "否"),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _curve_payload(rows: List[SceneEmotionTemperatureRow], plan: EmotionTemperatureCurvePlan) -> dict:
    points = []
    for idx, row in enumerate(rows, start=1):
        points.append(
            {
                "order": idx,
                "scene_id": row.scene_id,
                "intensity_level": row.intensity_level,
                "emotion_temperature": row.emotion_temperature,
                "emotion_direction": row.emotion_direction.value,
                "release_degree": row.release_degree,
                "has_reversal": row.has_reversal,
                "is_buffer": row.is_buffer,
                "has_emotion_misalignment": row.has_emotion_misalignment,
            }
        )
    return {
        "points": points,
        "opening_emotion": plan.opening_emotion,
        "ending_emotion": plan.ending_emotion,
        "echo_note": plan.echo_note,
        "reversal_points": list(plan.reversal_points),
        "empathy_peak_scene": plan.empathy_peak_scene,
        "cold_burst_scenes": list(plan.cold_burst_scenes),
        "numb_segment_notes": list(plan.numb_segment_notes),
        "rhythm_explanation": plan.rhythm_explanation,
    }


def _render_breathing_md(plan: EmotionTemperatureCurvePlan) -> str:
    lines = [
        "# Step7《情绪呼吸结构》",
        "",
        f"- 开场主导情绪：{plan.opening_emotion}",
        f"- 结尾主导情绪：{plan.ending_emotion}",
        f"- 开结尾呼应：{plan.echo_note}",
        f"- 共情峰值场景：{plan.empathy_peak_scene}",
        f"- 冷爆点场景：{', '.join(plan.cold_burst_scenes) if plan.cold_burst_scenes else '-'}",
        "",
        "## 节奏说明",
        plan.rhythm_explanation,
        "",
        "## 麻木段监测",
    ]
    if plan.numb_segment_notes:
        lines.extend([f"- {x}" for x in plan.numb_segment_notes])
    else:
        lines.append("- 未发现明显连续高温麻木段。")
    lines.append("")
    return "\n".join(lines)


def _render_reversal_md(rows: List[SceneEmotionTemperatureRow], plan: EmotionTemperatureCurvePlan) -> str:
    reversal_set = set(plan.reversal_points)
    lines = [
        "# Step7《情绪逆转点》",
        "",
        "| 场景 | 是否逆转 | 方向 | 指向对象 | 依据 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        has_rev = row.has_reversal or (row.scene_id in reversal_set)
        if not has_rev:
            continue
        lines.append(
            f"| {_md_safe(row.scene_id)} | 是 | {_md_safe(row.emotion_direction.value)} | {_md_safe(row.emotion_target)} | {_md_safe(row.rationale)} |"
        )
    if len(lines) == 4:
        lines.append("| - | 否 | - | - | 未识别到逆转点 |")
    lines.append("")
    return "\n".join(lines)


def _render_empathy_misalignment_md(rows: List[SceneEmotionTemperatureRow], plan: EmotionTemperatureCurvePlan) -> str:
    lines = [
        "# Step7《共情与错位地图》",
        "",
        f"- 共情峰值场景：{plan.empathy_peak_scene}",
        "",
        "| 场景 | 情绪指向对象 | 是否错位 | 期待问题 |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(row.emotion_target)} | {_md_safe('是' if row.has_emotion_misalignment else '否')} | {_md_safe(row.audience_expectation_question)} |"
        )
    lines.append("")
    return "\n".join(lines)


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
        "self_check": artifacts.self_check.model_dump(mode="json"),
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
    for p in paths:
        print(f"- {p}")


def _step5_bundle_from_tuple(payload: tuple) -> Step5Bundle:
    return Step5Bundle(
        user_input=payload[0],
        analysis=payload[1],
        card=payload[2],
        conflict_matrix=payload[3],
        character_matrix=list(payload[4]),
        dependency_arrows=list(payload[5]),
        axes=list(payload[6]),
        scenes=list(payload[7]),
        causal_cards=list(payload[8]),
        hooks=list(payload[9]),
        candidate_edges=list(payload[10]),
        weak_edges=list(payload[11]),
        main_chain=list(payload[12]),
        subline_reflows=list(payload[13]),
        node_table=payload[14],
        intensity_rows=list(payload[15]),
        retreat_map=list(payload[16]),
        irreversible_nodes=list(payload[17]),
        rhythm_plan=payload[18],
        amplifier_log=list(payload[19]),
        emotion_map=list(payload[20]),
    )


def _load_step6_trace(path: Path) -> Step6Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Step6Bundle(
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
    )


def _run_step6_from_step5_bundle(bundle: Step5Bundle, *, max_retries: int) -> Step6Bundle:
    pipeline = Stage6InformationReleasePipeline()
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = list(artifacts.self_check.retry_suggestions)

    return Step6Bundle(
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
    )


def _validate_step6_bundle(bundle: Step6Bundle) -> None:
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
    if not bundle.node_table.final_choice:
        missing.append("node_table.final_choice")
    if missing:
        raise SystemExit("step6 inputs missing required fields: " + ", ".join(missing) + ".")


def _run_until_step6_from_input(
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
) -> Step6Bundle:
    step5_tuple = _run_until_step5_from_input(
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
    )
    bundle = Step5Bundle(
        user_input=user_input,
        analysis=step5_tuple[0],
        card=step5_tuple[1],
        conflict_matrix=step5_tuple[2],
        character_matrix=list(step5_tuple[3]),
        dependency_arrows=list(step5_tuple[4]),
        axes=list(step5_tuple[5]),
        scenes=list(step5_tuple[6]),
        causal_cards=list(step5_tuple[7]),
        hooks=list(step5_tuple[8]),
        candidate_edges=list(step5_tuple[9]),
        weak_edges=list(step5_tuple[10]),
        main_chain=list(step5_tuple[11]),
        subline_reflows=list(step5_tuple[12]),
        node_table=step5_tuple[13],
        intensity_rows=list(step5_tuple[14]),
        retreat_map=list(step5_tuple[15]),
        irreversible_nodes=list(step5_tuple[16]),
        rhythm_plan=step5_tuple[17],
        amplifier_log=list(step5_tuple[18]),
        emotion_map=list(step5_tuple[19]),
    )
    return _run_step6_from_step5_bundle(bundle, max_retries=step6_max_retries)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 7 emotion-temperature curve and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step6 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 trace (04_trace.json).")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 trace (06_trace.json).")
    parser.add_argument("--step3-trace", type=str, default=None, help="Path to Step3 trace (04_trace.json).")
    parser.add_argument("--step4-trace", type=str, default=None, help="Path to Step4 trace (09_trace.json).")
    parser.add_argument("--step5-trace", type=str, default=None, help="Path to Step5 trace (09_trace.json).")
    parser.add_argument("--step6-trace", type=str, default=None, help="Path to Step6 trace (07_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step7", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step7 retries when self-check fails.")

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
    parser.add_argument("--seed-top-files", type=int, default=8, help="Used only when Step1 is run from input.")
    parser.add_argument("--retrieve-top-files", type=int, default=12, help="Used only when Step1 is run from input.")
    parser.add_argument("--containers-n", type=int, default=None, help="Used only when Step1 is run from input.")
    args = parser.parse_args()
    args = enforce_no_retry_in_production(args)

    user_input = (args.user_input or "").strip()
    bundle: Optional[Step6Bundle] = None
    tmp_id_hint = None

    if user_input:
        bundle = _run_until_step6_from_input(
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
        )
    else:
        step1_payload = None
        step2_payload = None
        step3_payload = None
        step4_payload = None
        step5_payload = None
        step6_payload = None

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
        else:
            latest6 = _find_latest_trace(Path("tmp/step6"), "07_trace.json")
            if latest6 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest6)
                step6_payload = _load_step6_trace(latest6)

        if step6_payload is None:
            if step5_payload is None:
                latest5 = _find_latest_trace(Path("tmp/step5"), "09_trace.json")
                if latest5 is None:
                    raise SystemExit("No Step6/Step5 trace found. Provide user_input or --step6-trace.")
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

        bundle = step6_payload

    _validate_step6_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step7",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage7EmotionTemperaturePipeline()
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
        print(f"[Step7] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    out_table = run_dir / "01_emotion_temperature_table.md"
    out_curve = run_dir / "02_emotion_temperature_curve.json"
    out_breathing = run_dir / "03_emotion_breathing_structure.md"
    out_reversal = run_dir / "04_emotion_reversal_points.md"
    out_empathy = run_dir / "05_empathy_misalignment_map.md"
    out_check = run_dir / "06_self_check.json"
    out_trace = run_dir / "07_trace.json"
    out_retry = run_dir / "08_retry_report.json"

    _write_text(out_table, _render_emotion_table_md(artifacts.emotion_rows))
    _write_text(out_curve, json.dumps(_curve_payload(artifacts.emotion_rows, artifacts.curve_plan), ensure_ascii=False, indent=2))
    _write_text(out_breathing, _render_breathing_md(artifacts.curve_plan))
    _write_text(out_reversal, _render_reversal_md(artifacts.emotion_rows, artifacts.curve_plan))
    _write_text(out_empathy, _render_empathy_misalignment_md(artifacts.emotion_rows, artifacts.curve_plan))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs(
        [
            out_table,
            out_curve,
            out_breathing,
            out_reversal,
            out_empathy,
            out_check,
            out_trace,
            out_retry,
        ]
    )


if __name__ == "__main__":
    main()
