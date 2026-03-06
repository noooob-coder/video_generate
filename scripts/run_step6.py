"""
Run Stage 6 information-release table and write artifacts to `tmp/`.

Input options:
1) Explicit previous outputs: --step1-trace + --step2-trace + --step3-trace + --step4-trace + --step5-trace
2) Minimal explicit: --step5-trace (must contain all Step1~Step5 fields)
3) Raw user_input (will run Step1 -> Step2 -> Step3 -> Step4 -> Step5 -> Step6)
4) Auto-load latest Step5 trace if no user_input provided

Outputs (per run):
- 01_cognitive_object_list.md
- 02_kip_list.md
- 03_kip_question_map.md
- 04_information_release_table.md
- 05_mislead_overturn_map.md
- 06_self_check.json
- 07_trace.json
- 08_retry_report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Iterable, List, Optional, Sequence, Tuple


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
    Stage6InformationReleasePipeline,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path, find_latest_trace  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_cognitive_objects_md(rows: Sequence[CognitiveObjectEntry]) -> str:
    lines = [
        "# Step6《认知对象清单》",
        "",
        "| 认知对象 | 内容描述 |",
        "|---|---|",
    ]
    for row in rows:
        lines.append(f"| {_md_safe(row.object_type.value)} | {_md_safe(row.description)} |")
    lines.append("")
    return "\n".join(lines)


def _render_kips_md(rows: Sequence[InformationKIP]) -> str:
    lines = [
        "# Step6《KIP 列表》",
        "",
        "| KIP | 认知对象 | 功能标签 | 认知变化 | 观众问题 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.kip_id)} | {_md_safe(row.cognitive_object.value)} | {_md_safe(row.function_tag.value)} | {_md_safe(row.cognition_shift)} | {_md_safe(row.audience_question)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_question_map_md(rows: Sequence[KIPQuestionMapRow]) -> str:
    lines = [
        "# Step6《KIP-观众问题对照表》",
        "",
        "| KIP | 观众问题 | 期待方向 |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {_md_safe(row.kip_id)} | {_md_safe(row.audience_question)} | {_md_safe(row.expected_direction)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_information_table_md(rows: Sequence[InformationReleaseRow]) -> str:
    lines = [
        "# Step6《信息释放表》",
        "",
        "| KIP | 认知对象 | 功能标签 | 观众问题 | 知情模式 | 认知状态 | 期待方向 | 情绪张力 | 判断立场 | 封锁机制 | 释放载体 | 放置位置 | 放置目的 | 误导依据 | 推翻依据 | 释放后变化 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(row.kip_id),
                    _md_safe(row.cognitive_object.value),
                    _md_safe(row.function_tag.value),
                    _md_safe(row.audience_question),
                    _md_safe(row.knowledge_mode.value),
                    _md_safe(row.audience_cognitive_state),
                    _md_safe(row.expectation_direction),
                    _md_safe(row.emotional_tension),
                    _md_safe(row.judgment_stance),
                    _md_safe(row.blocking_mechanism),
                    _md_safe(row.release_carrier),
                    _md_safe(row.intensity_position),
                    _md_safe(row.placement_purpose),
                    _md_safe(row.mislead_basis),
                    _md_safe(row.overturn_basis),
                    _md_safe(row.post_release_change),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_mislead_map_md(rows: Sequence[MisleadOverturnRow]) -> str:
    lines = [
        "# Step6《误导-推翻对照表》",
        "",
        "| KIP | 误导依据 | 推翻依据 |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| {_md_safe(row.kip_id)} | {_md_safe(row.mislead_basis)} | {_md_safe(row.overturn_basis)} |")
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
        "cognitive_objects": [r.model_dump(mode="json") for r in artifacts.cognitive_objects],
        "kips": [r.model_dump(mode="json") for r in artifacts.kips],
        "kip_question_map": [r.model_dump(mode="json") for r in artifacts.kip_question_map],
        "information_release_table": [r.model_dump(mode="json") for r in artifacts.information_release_table],
        "mislead_overturn_map": [r.model_dump(mode="json") for r in artifacts.mislead_overturn_map],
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


def _load_step5_trace(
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
    List[SceneIntensityScore],
    List[RetreatContractionEntry],
    List[IrreversibleNodeEntry],
    PressureRhythmPlan,
    List[AmplifierUsageEntry],
    List[EmotionTemperatureEntry],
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
    intensity_rows = [SceneIntensityScore(**x) for x in (data.get("intensity_rows") or [])]
    retreat_map = [RetreatContractionEntry(**x) for x in (data.get("retreat_map") or [])]
    irreversible_nodes = [IrreversibleNodeEntry(**x) for x in (data.get("irreversible_nodes") or [])]
    rhythm_plan = PressureRhythmPlan(**(data.get("rhythm_plan") or {}))
    amplifier_log = [AmplifierUsageEntry(**x) for x in (data.get("amplifier_log") or [])]
    emotion_map = [EmotionTemperatureEntry(**x) for x in (data.get("emotion_map") or [])]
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
        intensity_rows,
        retreat_map,
        irreversible_nodes,
        rhythm_plan,
        amplifier_log,
        emotion_map,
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
    step5_payload: Optional[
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
            List[SceneIntensityScore],
            List[RetreatContractionEntry],
            List[IrreversibleNodeEntry],
            PressureRhythmPlan,
            List[AmplifierUsageEntry],
            List[EmotionTemperatureEntry],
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
    List[SceneIntensityScore],
    List[RetreatContractionEntry],
    List[IrreversibleNodeEntry],
    PressureRhythmPlan,
    List[AmplifierUsageEntry],
    List[EmotionTemperatureEntry],
]:
    if not step5_payload:
        raise SystemExit("Step6 requires Step5 outputs. Provide --step5-trace or user_input.")

    (
        u5,
        a5,
        c5,
        m5,
        cm5,
        da5,
        ax5,
        sc5,
        cards5,
        hooks5,
        edges5,
        weak5,
        chain5,
        reflow5,
        nodes5,
        intensity5,
        retreat5,
        irreversible5,
        rhythm5,
        amp5,
        emo5,
    ) = step5_payload

    if step4_payload:
        _, a4, _, m4, cm4, da4, ax4, sc4, _, _, _, _, chain4, _, _ = step4_payload
        if a4.inspiration_source != a5.inspiration_source:
            raise SystemExit("step4-trace and step5-trace do not match (inspiration_source mismatch).")
        if m4.containers != m5.containers:
            raise SystemExit("step4-trace and step5-trace do not match (conflict_matrix mismatch).")
        if len(cm4) != len(cm5) or len(da4) != len(da5):
            raise SystemExit("step4-trace and step5-trace do not match (character/dependency length mismatch).")
        if len(ax4) != len(ax5) or len(sc4) != len(sc5):
            raise SystemExit("step4-trace and step5-trace do not match (axes/scenes length mismatch).")
        if len(chain4) != len(chain5):
            raise SystemExit("step4-trace and step5-trace do not match (main_chain length mismatch).")

    if step3_payload:
        _, a3, _, m3, cm3, da3, ax3, sc3 = step3_payload
        if a3.inspiration_source != a5.inspiration_source:
            raise SystemExit("step3-trace and step5-trace do not match (inspiration_source mismatch).")
        if m3.containers != m5.containers:
            raise SystemExit("step3-trace and step5-trace do not match (conflict_matrix mismatch).")
        if len(cm3) != len(cm5) or len(da3) != len(da5):
            raise SystemExit("step3-trace and step5-trace do not match (character/dependency length mismatch).")
        if len(ax3) != len(ax5) or len(sc3) != len(sc5):
            raise SystemExit("step3-trace and step5-trace do not match (axes/scenes length mismatch).")

    if step2_payload:
        _, a2, _, m2, cm2, da2 = step2_payload
        if a2.inspiration_source != a5.inspiration_source:
            raise SystemExit("step2-trace and step5-trace do not match (inspiration_source mismatch).")
        if m2.containers != m5.containers:
            raise SystemExit("step2-trace and step5-trace do not match (conflict_matrix mismatch).")
        if len(cm2) != len(cm5) or len(da2) != len(da5):
            raise SystemExit("step2-trace and step5-trace do not match (character/dependency length mismatch).")

    if step1_payload:
        _, a1, c1, m1 = step1_payload
        if a1.inspiration_source != a5.inspiration_source:
            raise SystemExit("step1-trace and step5-trace do not match (inspiration_source mismatch).")
        if c1.assertion != c5.assertion:
            raise SystemExit("step1-trace and step5-trace do not match (card assertion mismatch).")
        if m1.containers != m5.containers:
            raise SystemExit("step1-trace and step5-trace do not match (conflict_matrix containers mismatch).")

    missing: List[str] = []
    if not cm5:
        missing.append("character_matrix")
    if not da5:
        missing.append("dependency_arrows")
    if not ax5:
        missing.append("axes")
    if not sc5:
        missing.append("scenes")
    if not cards5:
        missing.append("causal_cards")
    if not hooks5:
        missing.append("hooks")
    if not edges5:
        missing.append("candidate_edges")
    if not chain5:
        missing.append("main_chain")
    if not nodes5.final_choice:
        missing.append("node_table.final_choice")
    if not intensity5:
        missing.append("intensity_rows")
    if not retreat5:
        missing.append("retreat_map")
    if not irreversible5:
        missing.append("irreversible_nodes")
    if not rhythm5.true_climax_scene:
        missing.append("rhythm_plan.true_climax_scene")
    if not amp5:
        missing.append("amplifier_log")
    if not emo5:
        missing.append("emotion_map")
    if missing:
        raise SystemExit("step5-trace missing previous-step outputs: " + ", ".join(missing) + ".")

    return (
        u5,
        a5,
        c5,
        m5,
        cm5,
        da5,
        ax5,
        sc5,
        cards5,
        hooks5,
        edges5,
        weak5,
        chain5,
        reflow5,
        nodes5,
        intensity5,
        retreat5,
        irreversible5,
        rhythm5,
        amp5,
        emo5,
    )


def _run_until_step5_from_input(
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
    List[SceneIntensityScore],
    List[RetreatContractionEntry],
    List[IrreversibleNodeEntry],
    PressureRhythmPlan,
    List[AmplifierUsageEntry],
    List[EmotionTemperatureEntry],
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

    step5 = Stage5PressurePipeline()
    notes5: List[str] = []
    a5 = None
    for _ in range(max(0, int(step5_max_retries)) + 1):
        a5 = step5.run(
            user_input,
            analysis=a1.analysis,
            card=a1.card,
            conflict_matrix=a1.matrix,
            character_matrix=a2.character_matrix,
            dependency_arrows=a2.dependency_arrows,
            axes=a3.axes,
            scenes=a3.scenes,
            causal_cards=a4.causal_cards,
            hooks=a4.hooks,
            candidate_edges=a4.candidate_edges,
            weak_edges=a4.weak_edges,
            main_chain=a4.main_chain,
            subline_reflows=a4.subline_reflows,
            node_table=a4.node_table,
            revision_notes=notes5,
        )
        if a5.self_check.passed:
            break
        notes5 = list(a5.self_check.retry_suggestions)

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
        a5.intensity_rows,
        a5.retreat_map,
        a5.irreversible_nodes,
        a5.rhythm_plan,
        a5.amplifier_log,
        a5.emotion_map,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 6 information-release table and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step5 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 trace (04_trace.json).")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 trace (06_trace.json).")
    parser.add_argument("--step3-trace", type=str, default=None, help="Path to Step3 trace (04_trace.json).")
    parser.add_argument("--step4-trace", type=str, default=None, help="Path to Step4 trace (09_trace.json).")
    parser.add_argument(
        "--step5-trace",
        type=str,
        default=None,
        help="Path to Step5 trace (09_trace.json, must include Step1~Step5 fields).",
    )
    parser.add_argument("--out-root", type=str, default="tmp/step6", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step6 retries when self-check fails.")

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
    intensity_rows = None
    retreat_map = None
    irreversible_nodes = None
    rhythm_plan = None
    amplifier_log = None
    emotion_map = None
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
            intensity_rows,
            retreat_map,
            irreversible_nodes,
            rhythm_plan,
            amplifier_log,
            emotion_map,
        ) = _run_until_step5_from_input(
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
        )
    else:
        step1_payload = None
        step2_payload = None
        step3_payload = None
        step4_payload = None
        step5_payload = None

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
        else:
            latest = _find_latest_trace(Path("tmp/step5"), "09_trace.json")
            if latest is None:
                raise SystemExit("No Step5 trace found. Provide user_input or --step5-trace.")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest)
            step5_payload = _load_step5_trace(latest)

        merged = _merge_previous_outputs(
            step1_payload=step1_payload,
            step2_payload=step2_payload,
            step3_payload=step3_payload,
            step4_payload=step4_payload,
            step5_payload=step5_payload,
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
            intensity_rows,
            retreat_map,
            irreversible_nodes,
            rhythm_plan,
            amplifier_log,
            emotion_map,
        ) = merged

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step6",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage6InformationReleasePipeline()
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
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            irreversible_nodes=irreversible_nodes,
            rhythm_plan=rhythm_plan,
            amplifier_log=amplifier_log,
            emotion_map=emotion_map,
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
        print(f"[Step6] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    out_objects = run_dir / "01_cognitive_object_list.md"
    out_kips = run_dir / "02_kip_list.md"
    out_qmap = run_dir / "03_kip_question_map.md"
    out_table = run_dir / "04_information_release_table.md"
    out_mislead = run_dir / "05_mislead_overturn_map.md"
    out_check = run_dir / "06_self_check.json"
    out_trace = run_dir / "07_trace.json"
    out_retry = run_dir / "08_retry_report.json"

    _write_text(out_objects, _render_cognitive_objects_md(artifacts.cognitive_objects))
    _write_text(out_kips, _render_kips_md(artifacts.kips))
    _write_text(out_qmap, _render_question_map_md(artifacts.kip_question_map))
    _write_text(out_table, _render_information_table_md(artifacts.information_release_table))
    _write_text(out_mislead, _render_mislead_map_md(artifacts.mislead_overturn_map))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs(
        [
            out_objects,
            out_kips,
            out_qmap,
            out_table,
            out_mislead,
            out_check,
            out_trace,
            out_retry,
        ]
    )


if __name__ == "__main__":
    main()
