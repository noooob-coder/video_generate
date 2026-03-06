"""
Run Stage 5 pressure blueprint and write artifacts to `tmp/`.

Input options:
1) Explicit previous outputs: --step1-trace + --step2-trace + --step3-trace + --step4-trace
2) Minimal explicit: --step4-trace (must contain all Step1~Step4 fields)
3) Raw user_input (will run Step1 -> Step2 -> Step3 -> Step4 -> Step5)
4) Auto-load latest Step4 trace if no user_input provided

Outputs (per run):
- 01_scene_intensity_scores.md
- 02_intensity_curve.json
- 03_retreat_contraction_map.md
- 04_irreversible_nodes.md
- 05_pressure_rhythm.md
- 06_amplifier_log.md
- 07_emotion_temperature_map.md
- 08_self_check.json
- 09_trace.json
- 10_retry_report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models import (  # noqa: E402
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureEntry,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneIntensityScore,
    SceneMatrixRow,
    SublineReflow,
)
from src.script_generator import (  # noqa: E402
    Stage1Step1Pipeline,
    Stage2CharacterPipeline,
    Stage3SceneMatrixPipeline,
    Stage4CausalityPipeline,
    Stage5PressurePipeline,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path, find_latest_trace  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_intensity_md(rows: Sequence[SceneIntensityScore]) -> str:
    lines = [
        "# Step5《场景强度评分表》",
        "",
        "| 场景 | 风险 | 不可逆 | 时间压力 | 波及范围 | 原始分 | 综合分 | 与前场差值 | 放大器 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(str(row.risk_level)),
                    _md_safe(str(row.irreversibility)),
                    _md_safe(str(row.time_pressure)),
                    _md_safe(str(row.impact_scope)),
                    _md_safe(str(row.raw_score)),
                    _md_safe(str(row.combined_score)),
                    _md_safe(str(row.delta_from_previous)),
                    _md_safe(" / ".join(row.amplifiers_applied) if row.amplifiers_applied else "-"),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _curve_payload(rows: Sequence[SceneIntensityScore], plan: PressureRhythmPlan) -> dict:
    points = []
    for idx, row in enumerate(rows, start=1):
        points.append(
            {
                "order": idx,
                "scene_id": row.scene_id,
                "raw_score": row.raw_score,
                "combined_score": row.combined_score,
                "delta_from_previous": row.delta_from_previous,
            }
        )
    return {
        "points": points,
        "phase_one_scenes": list(plan.phase_one_scenes),
        "phase_two_scenes": list(plan.phase_two_scenes),
        "phase_three_scenes": list(plan.phase_three_scenes),
        "fake_climax_scene": plan.fake_climax_scene,
        "true_climax_scene": plan.true_climax_scene,
        "buffer_scenes": list(plan.buffer_scenes),
    }


def _render_retreat_md(rows: Sequence[RetreatContractionEntry]) -> str:
    lines = [
        "# Step5《退路收缩清单》",
        "",
        "| 场景 | 关闭退路 | 损失资源 | 新增约束 | 剩余退路数 | 剩余退路 |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.scene_id),
                    _md_safe(" / ".join(row.closed_routes) if row.closed_routes else "-"),
                    _md_safe(" / ".join(row.lost_resources) if row.lost_resources else "-"),
                    _md_safe(" / ".join(row.new_constraints) if row.new_constraints else "-"),
                    _md_safe(str(row.remaining_route_count)),
                    _md_safe(" / ".join(row.remaining_routes) if row.remaining_routes else "-"),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_nodes_md(rows: Sequence[IrreversibleNodeEntry]) -> str:
    lines = [
        "# Step5《不可逆节点说明书》",
        "",
        "| 节点类型 | 场景 | 为什么不可逆 | 影响范围 | 矩阵变化 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.node_type)} | {_md_safe(row.scene_id)} | {_md_safe(row.why_irreversible)} | {_md_safe(row.impact_scope_note)} | {_md_safe(row.matrix_change_note)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_rhythm_md(plan: PressureRhythmPlan) -> str:
    lines = [
        "# Step5《压力节奏说明》",
        "",
        "## 三段式结构",
        f"- 第一阶段（风险显性化）：{', '.join(plan.phase_one_scenes) if plan.phase_one_scenes else '-'}",
        f"- 第二阶段（退路收缩）：{', '.join(plan.phase_two_scenes) if plan.phase_two_scenes else '-'}",
        f"- 第三阶段（不可逆）：{', '.join(plan.phase_three_scenes) if plan.phase_three_scenes else '-'}",
        "",
        "## 高潮设计",
        f"- 假高潮：{plan.fake_climax_scene}",
        f"- 真高潮：{plan.true_climax_scene}",
        f"- 缓冲场景：{', '.join(plan.buffer_scenes) if plan.buffer_scenes else '-'}",
        "",
        "## 说明",
        plan.explanation,
        "",
    ]
    return "\n".join(lines)


def _render_amplifier_md(rows: Sequence[AmplifierUsageEntry]) -> str:
    lines = [
        "# Step5《强度放大器使用记录》",
        "",
        "| 场景 | 放大器 | 依据 |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(' / '.join(row.amplifiers) if row.amplifiers else '-')} | {_md_safe(row.evidence)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_emotion_md(rows: Sequence[EmotionTemperatureEntry]) -> str:
    lines = [
        "# Step5《情绪温度图》",
        "",
        "| 场景 | 温度(1-5) | 状态 | 功能 | 依据 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.scene_id)} | {_md_safe(str(row.temperature))} | {_md_safe(row.state)} | {_md_safe(row.function)} | {_md_safe(row.reason)} |"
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
        "dependency_arrows": [d.model_dump() for d in artifacts.dependency_arrows],
        "axes": [a.model_dump(mode="json") for a in artifacts.axes],
        "scenes": [s.model_dump(mode="json") for s in artifacts.scenes],
        "causal_cards": [c.model_dump(mode="json") for c in artifacts.causal_cards],
        "hooks": [h.model_dump(mode="json") for h in artifacts.hooks],
        "candidate_edges": [e.model_dump(mode="json") for e in artifacts.candidate_edges],
        "weak_edges": [e.model_dump(mode="json") for e in artifacts.weak_edges],
        "main_chain": list(artifacts.main_chain),
        "subline_reflows": [s.model_dump(mode="json") for s in artifacts.subline_reflows],
        "node_table": artifacts.node_table.model_dump(mode="json"),
        "intensity_rows": [r.model_dump(mode="json") for r in artifacts.intensity_rows],
        "retreat_map": [r.model_dump(mode="json") for r in artifacts.retreat_map],
        "irreversible_nodes": [r.model_dump(mode="json") for r in artifacts.irreversible_nodes],
        "rhythm_plan": artifacts.rhythm_plan.model_dump(mode="json"),
        "amplifier_log": [r.model_dump(mode="json") for r in artifacts.amplifier_log],
        "emotion_map": [r.model_dump(mode="json") for r in artifacts.emotion_map],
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
    for p in paths:
        print(f"- {p}")


def _find_latest_trace(root: Path, trace_name: str) -> Optional[Path]:
    return find_latest_trace(root, trace_name)


def _load_step1_trace(path: Path) -> Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix]:
    data = json.loads(path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    matrix = ConflictRealitySliceMatrix(**data.get("matrix", data.get("conflict_matrix", {})))
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return user_input, analysis, card, matrix


def _load_step2_trace(
    path: Path,
) -> Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    conflict_matrix = ConflictRealitySliceMatrix(**data.get("conflict_matrix", data.get("matrix", {})))
    character_matrix = [CharacterMatrixRole(**x) for x in (data.get("character_matrix") or [])]
    dependency_arrows = [DependencyArrow(**x) for x in (data.get("dependency_arrows") or [])]
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows


def _load_step3_trace(
    path: Path,
) -> Tuple[
    str,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    ConflictRealitySliceMatrix,
    List[CharacterMatrixRole],
    List[DependencyArrow],
    List[SceneConflictAxis],
    List[SceneMatrixRow],
]:
    data = json.loads(path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    conflict_matrix = ConflictRealitySliceMatrix(**data.get("conflict_matrix", data.get("matrix", {})))
    character_matrix = [CharacterMatrixRole(**x) for x in (data.get("character_matrix") or [])]
    dependency_arrows = [DependencyArrow(**x) for x in (data.get("dependency_arrows") or [])]
    axes = [SceneConflictAxis(**x) for x in (data.get("axes") or [])]
    scenes = [SceneMatrixRow(**x) for x in (data.get("scenes") or [])]
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows, axes, scenes


def _load_step4_trace(
    path: Path,
) -> Tuple[
    str,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    ConflictRealitySliceMatrix,
    List[CharacterMatrixRole],
    List[DependencyArrow],
    List[SceneConflictAxis],
    List[SceneMatrixRow],
    List[SceneCausalCard],
    List[SceneConsequenceHook],
    List[CausalEdge],
    List[CausalEdge],
    List[str],
    List[SublineReflow],
    CausalChainNodeTable,
]:
    data = json.loads(path.read_text(encoding="utf-8"))
    analysis = InspirationAnalysis(**data["analysis"])
    card = PhilosophicalPropositionCard(**data["card"])
    conflict_matrix = ConflictRealitySliceMatrix(**data.get("conflict_matrix", data.get("matrix", {})))
    character_matrix = [CharacterMatrixRole(**x) for x in (data.get("character_matrix") or [])]
    dependency_arrows = [DependencyArrow(**x) for x in (data.get("dependency_arrows") or [])]
    axes = [SceneConflictAxis(**x) for x in (data.get("axes") or [])]
    scenes = [SceneMatrixRow(**x) for x in (data.get("scenes") or [])]
    causal_cards = [SceneCausalCard(**x) for x in (data.get("causal_cards") or [])]
    hooks = [SceneConsequenceHook(**x) for x in (data.get("hooks") or [])]
    candidate_edges = [CausalEdge(**x) for x in (data.get("candidate_edges") or [])]
    weak_edges = [CausalEdge(**x) for x in (data.get("weak_edges") or [])]
    main_chain = [str(x) for x in (data.get("main_chain") or []) if str(x).strip()]
    subline_reflows = [SublineReflow(**x) for x in (data.get("subline_reflows") or [])]
    node_table = CausalChainNodeTable(**(data.get("node_table") or {}))
    user_input = str(data.get("user_input", analysis.inspiration_source)).strip()
    return (
        user_input,
        analysis,
        card,
        conflict_matrix,
        character_matrix,
        dependency_arrows,
        axes,
        scenes,
        causal_cards,
        hooks,
        candidate_edges,
        weak_edges,
        main_chain,
        subline_reflows,
        node_table,
    )


def _merge_previous_outputs(
    *,
    step1_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix]],
    step2_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow]]],
    step3_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow], List[SceneConflictAxis], List[SceneMatrixRow]]],
    step4_payload: Optional[
        Tuple[
            str,
            InspirationAnalysis,
            PhilosophicalPropositionCard,
            ConflictRealitySliceMatrix,
            List[CharacterMatrixRole],
            List[DependencyArrow],
            List[SceneConflictAxis],
            List[SceneMatrixRow],
            List[SceneCausalCard],
            List[SceneConsequenceHook],
            List[CausalEdge],
            List[CausalEdge],
            List[str],
            List[SublineReflow],
            CausalChainNodeTable,
        ]
    ],
) -> Tuple[
    str,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    ConflictRealitySliceMatrix,
    List[CharacterMatrixRole],
    List[DependencyArrow],
    List[SceneConflictAxis],
    List[SceneMatrixRow],
    List[SceneCausalCard],
    List[SceneConsequenceHook],
    List[CausalEdge],
    List[CausalEdge],
    List[str],
    List[SublineReflow],
    CausalChainNodeTable,
]:
    if not step4_payload:
        raise SystemExit("Step5 requires Step4 outputs. Provide --step4-trace or user_input.")

    (
        u4,
        a4,
        c4,
        m4,
        cm4,
        da4,
        ax4,
        sc4,
        cards4,
        hooks4,
        edges4,
        weak4,
        chain4,
        reflow4,
        nodes4,
    ) = step4_payload

    if step3_payload:
        _, a3, _, m3, cm3, da3, ax3, sc3 = step3_payload
        if a3.inspiration_source != a4.inspiration_source:
            raise SystemExit("step3-trace and step4-trace do not match (inspiration_source mismatch).")
        if m3.containers != m4.containers:
            raise SystemExit("step3-trace and step4-trace do not match (conflict_matrix mismatch).")
        if len(cm3) != len(cm4) or len(da3) != len(da4):
            raise SystemExit("step3-trace and step4-trace do not match (character/dependency length mismatch).")
        if len(ax3) != len(ax4) or len(sc3) != len(sc4):
            raise SystemExit("step3-trace and step4-trace do not match (axes/scenes length mismatch).")

    if step2_payload:
        _, a2, _, m2, cm2, da2 = step2_payload
        if a2.inspiration_source != a4.inspiration_source:
            raise SystemExit("step2-trace and step4-trace do not match (inspiration_source mismatch).")
        if m2.containers != m4.containers:
            raise SystemExit("step2-trace and step4-trace do not match (conflict_matrix mismatch).")
        if len(cm2) != len(cm4) or len(da2) != len(da4):
            raise SystemExit("step2-trace and step4-trace do not match (character/dependency length mismatch).")

    if step1_payload:
        _, a1, c1, m1 = step1_payload
        if a1.inspiration_source != a4.inspiration_source:
            raise SystemExit("step1-trace and step4-trace do not match (inspiration_source mismatch).")
        if c1.assertion != c4.assertion:
            raise SystemExit("step1-trace and step4-trace do not match (card assertion mismatch).")
        if m1.containers != m4.containers:
            raise SystemExit("step1-trace and step4-trace do not match (conflict_matrix containers mismatch).")

    missing: List[str] = []
    if not cm4:
        missing.append("character_matrix")
    if not da4:
        missing.append("dependency_arrows")
    if not ax4:
        missing.append("axes")
    if not sc4:
        missing.append("scenes")
    if not cards4:
        missing.append("causal_cards")
    if not hooks4:
        missing.append("hooks")
    if not edges4:
        missing.append("candidate_edges")
    if not chain4:
        missing.append("main_chain")
    if not nodes4.final_choice:
        missing.append("node_table.final_choice")
    if missing:
        raise SystemExit("step4-trace missing previous-step outputs: " + ", ".join(missing) + ".")

    return (
        u4,
        a4,
        c4,
        m4,
        cm4,
        da4,
        ax4,
        sc4,
        cards4,
        hooks4,
        edges4,
        weak4,
        chain4,
        reflow4,
        nodes4,
    )


def _run_until_step4_from_input(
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
) -> Tuple[
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    ConflictRealitySliceMatrix,
    List[CharacterMatrixRole],
    List[DependencyArrow],
    List[SceneConflictAxis],
    List[SceneMatrixRow],
    List[SceneCausalCard],
    List[SceneConsequenceHook],
    List[CausalEdge],
    List[CausalEdge],
    List[str],
    List[SublineReflow],
    CausalChainNodeTable,
]:
    step1 = Stage1Step1Pipeline()
    a1 = step1.run(
        user_input,
        seed_top_files=seed_top_files,
        retrieve_top_files=retrieve_top_files,
        containers_n=containers_n,
    )

    step2 = Stage2CharacterPipeline()
    notes2: List[str] = []
    a2 = None
    for _ in range(max(0, int(step2_max_retries)) + 1):
        a2 = step2.run(
            user_input,
            analysis=a1.analysis,
            card=a1.card,
            matrix=a1.matrix,
            slot_min=slot_min,
            slot_max=slot_max,
            revision_notes=notes2,
        )
        if a2.self_check.passed:
            break
        notes2 = list(a2.self_check.retry_suggestions)

    step3 = Stage3SceneMatrixPipeline()
    notes3: List[str] = []
    a3 = None
    for _ in range(max(0, int(step3_max_retries)) + 1):
        a3 = step3.run(
            user_input,
            analysis=a1.analysis,
            card=a1.card,
            conflict_matrix=a1.matrix,
            character_matrix=a2.character_matrix,
            dependency_arrows=a2.dependency_arrows,
            axes_min=axes_min,
            axes_max=axes_max,
            scenes_min=scenes_min,
            scenes_max=scenes_max,
            revision_notes=notes3,
        )
        if a3.self_check.passed:
            break
        notes3 = list(a3.self_check.retry_suggestions)

    step4 = Stage4CausalityPipeline()
    notes4: List[str] = []
    a4 = None
    for _ in range(max(0, int(step4_max_retries)) + 1):
        a4 = step4.run(
            user_input,
            analysis=a1.analysis,
            card=a1.card,
            conflict_matrix=a1.matrix,
            character_matrix=a2.character_matrix,
            dependency_arrows=a2.dependency_arrows,
            axes=a3.axes,
            scenes=a3.scenes,
            revision_notes=notes4,
        )
        if a4.self_check.passed:
            break
        notes4 = list(a4.self_check.retry_suggestions)

    return (
        a1.analysis,
        a1.card,
        a1.matrix,
        a2.character_matrix,
        a2.dependency_arrows,
        a3.axes,
        a3.scenes,
        a4.causal_cards,
        a4.hooks,
        a4.candidate_edges,
        a4.weak_edges,
        a4.main_chain,
        a4.subline_reflows,
        a4.node_table,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 5 pressure blueprint and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step4 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 trace (04_trace.json).")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 trace (06_trace.json).")
    parser.add_argument("--step3-trace", type=str, default=None, help="Path to Step3 trace (04_trace.json).")
    parser.add_argument(
        "--step4-trace",
        type=str,
        default=None,
        help="Path to Step4 trace (09_trace.json, must include Step1~Step4 fields).",
    )
    parser.add_argument("--out-root", type=str, default="tmp/step5", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step5 retries when self-check fails.")

    parser.add_argument("--slot-min", type=int, default=6, help="Used only when Step2 is run from input.")
    parser.add_argument("--slot-max", type=int, default=10, help="Used only when Step2 is run from input.")
    parser.add_argument("--step2-max-retries", type=int, default=2, help="Used only when Step2 is run from input.")
    parser.add_argument("--axes-min", type=int, default=6, help="Used only when Step3 is run from input.")
    parser.add_argument("--axes-max", type=int, default=12, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-min", type=int, default=8, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-max", type=int, default=15, help="Used only when Step3 is run from input.")
    parser.add_argument("--step3-max-retries", type=int, default=2, help="Used only when Step3 is run from input.")
    parser.add_argument("--step4-max-retries", type=int, default=2, help="Used only when Step4 is run from input.")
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
    axes = None
    scenes = None
    causal_cards = None
    hooks = None
    candidate_edges = None
    weak_edges = None
    main_chain = None
    subline_reflows = None
    node_table = None
    tmp_id_hint = None

    if user_input:
        (
            analysis,
            card,
            conflict_matrix,
            character_matrix,
            dependency_arrows,
            axes,
            scenes,
            causal_cards,
            hooks,
            candidate_edges,
            weak_edges,
            main_chain,
            subline_reflows,
            node_table,
        ) = _run_until_step4_from_input(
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
        )
    else:
        step1_payload = None
        step2_payload = None
        step3_payload = None
        step4_payload = None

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
        else:
            latest = _find_latest_trace(Path("tmp/step4"), "09_trace.json")
            if latest is None:
                raise SystemExit("No Step4 trace found. Provide user_input or --step4-trace.")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest)
            step4_payload = _load_step4_trace(latest)

        merged = _merge_previous_outputs(
            step1_payload=step1_payload,
            step2_payload=step2_payload,
            step3_payload=step3_payload,
            step4_payload=step4_payload,
        )
        (
            user_input,
            analysis,
            card,
            conflict_matrix,
            character_matrix,
            dependency_arrows,
            axes,
            scenes,
            causal_cards,
            hooks,
            candidate_edges,
            weak_edges,
            main_chain,
            subline_reflows,
            node_table,
        ) = merged

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step5",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage5PressurePipeline()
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
            axes=axes,
            scenes=scenes,
            causal_cards=causal_cards,
            hooks=hooks,
            candidate_edges=candidate_edges,
            weak_edges=weak_edges,
            main_chain=main_chain,
            subline_reflows=subline_reflows,
            node_table=node_table,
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
        print(f"[Step5] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    out_scores = run_dir / "01_scene_intensity_scores.md"
    out_curve = run_dir / "02_intensity_curve.json"
    out_retreat = run_dir / "03_retreat_contraction_map.md"
    out_nodes = run_dir / "04_irreversible_nodes.md"
    out_rhythm = run_dir / "05_pressure_rhythm.md"
    out_amplifier = run_dir / "06_amplifier_log.md"
    out_emotion = run_dir / "07_emotion_temperature_map.md"
    out_check = run_dir / "08_self_check.json"
    out_trace = run_dir / "09_trace.json"
    out_retry = run_dir / "10_retry_report.json"

    _write_text(out_scores, _render_intensity_md(artifacts.intensity_rows))
    _write_text(out_curve, json.dumps(_curve_payload(artifacts.intensity_rows, artifacts.rhythm_plan), ensure_ascii=False, indent=2))
    _write_text(out_retreat, _render_retreat_md(artifacts.retreat_map))
    _write_text(out_nodes, _render_nodes_md(artifacts.irreversible_nodes))
    _write_text(out_rhythm, _render_rhythm_md(artifacts.rhythm_plan))
    _write_text(out_amplifier, _render_amplifier_md(artifacts.amplifier_log))
    _write_text(out_emotion, _render_emotion_md(artifacts.emotion_map))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs(
        [
            out_scores,
            out_curve,
            out_retreat,
            out_nodes,
            out_rhythm,
            out_amplifier,
            out_emotion,
            out_check,
            out_trace,
            out_retry,
        ]
    )


if __name__ == "__main__":
    main()
