"""
Run Stage 4 causal chain and write artifacts to `tmp/`.

Input options:
1) Explicit previous outputs: --step1-trace + --step2-trace + --step3-trace
2) Minimal explicit: --step3-trace (must contain all Step1/Step2/Step3 fields)
3) Raw user_input (will run Step1 -> Step2 -> Step3 -> Step4)
4) Auto-load latest Step3 trace if no user_input provided

Outputs (per run):
- 01_scene_causal_cards.md
- 02_causal_type_table.md
- 03_hooks_and_needs.md
- 04_candidate_edges.md
- 05_main_chain.md
- 06_subline_reflow.md
- 07_weak_edges.md
- 08_self_check.json
- 09_trace.json
- 10_retry_report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models import (  # noqa: E402
    CausalTypeDefinition,
    CausalType,
    CausalEdge,
    CausalChainNodeTable,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneMatrixRow,
    SublineReflow,
)
from src.script_generator import (  # noqa: E402
    Stage1Step1Pipeline,
    Stage2CharacterPipeline,
    Stage3SceneMatrixPipeline,
    Stage4CausalityPipeline,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path, find_latest_trace  # noqa: E402
from runtime_policy import enforce_no_retry_in_production


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_cards_md(cards: List[SceneCausalCard]) -> str:
    lines = [
        "# Step4《场景因果卡》",
        "",
        "| 场景 | 参与者 | 目标 | 阻力 | 选择 | 行动 | 结果 | 代价 | 新信息 | 矩阵变化 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in cards:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(c.scene_id),
                    _md_safe(" / ".join(c.participants)),
                    _md_safe(c.goal),
                    _md_safe(c.resistance),
                    _md_safe(c.choice),
                    _md_safe(c.action),
                    _md_safe(c.result),
                    _md_safe(c.cost),
                    _md_safe(c.new_information),
                    _md_safe(c.matrix_change),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_type_table_md(type_table: List[CausalTypeDefinition]) -> str:
    lines = [
        "# Step4《因果类型表》",
        "",
        "| 因果类型 | 定义 | 使用规则 |",
        "|---|---|---|",
    ]
    for t in type_table:
        lines.append(
            f"| {_md_safe(t.causal_type.value)} | {_md_safe(t.definition)} | {_md_safe(t.usage_rule)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_hooks_md(hooks: List[SceneConsequenceHook]) -> str:
    lines = [
        "# Step4《后果钩子与需求池》",
        "",
        "| 场景 | 结果钩子（World state） | 债务钩子（Debt） | 触发钩子（Trigger） | 未解决需求 |",
        "|---|---|---|---|---|",
    ]
    for h in hooks:
        lines.append(
            f"| {_md_safe(h.scene_id)} | {_md_safe(h.world_state_hook)} | {_md_safe(h.debt_hook)} | {_md_safe(h.trigger_hook)} | {_md_safe(h.unresolved_need)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_edges_md(edges: List[CausalEdge]) -> str:
    lines = [
        "# Step4《候选因果边》",
        "",
        "| 边 | From -> To | 因果类型 | 钩子 -> 需求 | 三重所以（外部/人物/时间） | 强度 | 检测未过项 | 修复动作 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e in edges:
        types = " + ".join([t.value for t in e.causal_types]) if e.causal_types else CausalType.DECISION.value
        trip = f"外部:{e.external_so_what}；人物:{e.character_so_what}；时间:{e.temporal_so_what}"
        failed = " / ".join(e.failed_checks) if e.failed_checks else "通过"
        lines.append(
            "| "
            + " | ".join(
                [
                    _md_safe(e.edge_id),
                    _md_safe(f"{e.from_scene} -> {e.to_scene}"),
                    _md_safe(types),
                    _md_safe(f"{e.hook_used} -> {e.target_need}"),
                    _md_safe(trip),
                    _md_safe(str(e.strength_score)),
                    _md_safe(failed),
                    _md_safe(e.repair_action),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_main_chain_md(
    main_chain: List[str],
    node_table: CausalChainNodeTable,
    edges: List[CausalEdge],
) -> str:
    lines = ["# Step4《主因果链》", ""]
    lines.append("链路：")
    lines.append(" -> ".join(main_chain) if main_chain else "(empty)")
    lines.append("")

    lines.append("## 关键节点")
    lines.append(f"- 起爆点：{node_table.ignition_point}")
    lines.append(f"- 第一次重大代价：{node_table.first_major_cost}")
    lines.append(f"- 不可逆机制：{node_table.irreversible_mechanism}")
    lines.append(f"- 崩塌点：{node_table.collapse_point}")
    lines.append(f"- 终局选择：{node_table.final_choice}")
    lines.append("")

    edge_map = {(e.from_scene, e.to_scene): e for e in edges}
    lines.append("## 主链三重所以")
    for i in range(len(main_chain) - 1):
        src = main_chain[i]
        dst = main_chain[i + 1]
        edge = edge_map.get((src, dst))
        if not edge:
            continue
        lines.append(f"### {src} -> {dst}")
        lines.append(f"- 外部所以：{edge.external_so_what}")
        lines.append(f"- 人物所以：{edge.character_so_what}")
        lines.append(f"- 时间所以：{edge.temporal_so_what}")
        lines.append(f"- 强度：{edge.strength_score}")
        lines.append("")
    return "\n".join(lines)


def _render_subline_md(items: List[SublineReflow]) -> str:
    lines = [
        "# Step4《副线回流表》",
        "",
        "| 副线场景 | 进入主线 | 反噬主线 | 回流句 |",
        "|---|---|---|---|",
    ]
    for it in items:
        lines.append(
            f"| {_md_safe(it.sub_scene)} | {_md_safe(it.enter_main_scene)} | {_md_safe(it.backflow_main_scene)} | {_md_safe(it.backflow_statement)} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_weak_edges_md(items: List[CausalEdge]) -> str:
    lines = [
        "# Step4《弱连接清单与修复》",
        "",
        "| 边 | 强度 | 未过项 | 修复动作 |",
        "|---|---|---|---|",
    ]
    for e in items:
        failed = " / ".join(e.failed_checks) if e.failed_checks else "-"
        lines.append(
            f"| {_md_safe(e.from_scene + ' -> ' + e.to_scene)} | {_md_safe(str(e.strength_score))} | {_md_safe(failed)} | {_md_safe(e.repair_action)} |"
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
        "causal_type_table": [t.model_dump(mode="json") for t in artifacts.causal_type_table],
        "hooks": [h.model_dump(mode="json") for h in artifacts.hooks],
        "candidate_edges": [e.model_dump(mode="json") for e in artifacts.candidate_edges],
        "weak_edges": [e.model_dump(mode="json") for e in artifacts.weak_edges],
        "main_chain": list(artifacts.main_chain),
        "subline_reflows": [s.model_dump(mode="json") for s in artifacts.subline_reflows],
        "node_table": artifacts.node_table.model_dump(mode="json"),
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


def _merge_previous_outputs(
    *,
    step1_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix]],
    step2_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow]]],
    step3_payload: Optional[Tuple[str, InspirationAnalysis, PhilosophicalPropositionCard, ConflictRealitySliceMatrix, List[CharacterMatrixRole], List[DependencyArrow], List[SceneConflictAxis], List[SceneMatrixRow]]],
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
    if not step3_payload:
        raise SystemExit("Step4 requires Step3 outputs. Provide --step3-trace or user_input.")

    u3, a3, c3, m3, cm3, da3, ax3, sc3 = step3_payload

    if step2_payload:
        _, a2, c2, m2, cm2, da2 = step2_payload
        if a2.inspiration_source != a3.inspiration_source:
            raise SystemExit("step2-trace and step3-trace do not match (inspiration_source mismatch).")
        if len(cm2) != len(cm3):
            raise SystemExit("step2-trace and step3-trace do not match (character_matrix length mismatch).")
        if len(da2) != len(da3):
            raise SystemExit("step2-trace and step3-trace do not match (dependency_arrows length mismatch).")
        if m2.containers != m3.containers:
            raise SystemExit("step2-trace and step3-trace do not match (conflict_matrix mismatch).")
        _ = (a2, c2)  # validated by source and matrix; keep step3 as canonical.

    if step1_payload:
        _, a1, c1, m1 = step1_payload
        if a1.inspiration_source != a3.inspiration_source:
            raise SystemExit("step1-trace and step3-trace do not match (inspiration_source mismatch).")
        if c1.assertion != c3.assertion:
            raise SystemExit("step1-trace and step3-trace do not match (card assertion mismatch).")
        if m1.containers != m3.containers:
            raise SystemExit("step1-trace and step3-trace do not match (conflict_matrix containers mismatch).")

    missing_fields: List[str] = []
    if not cm3:
        missing_fields.append("character_matrix")
    if not da3:
        missing_fields.append("dependency_arrows")
    if not ax3:
        missing_fields.append("axes")
    if not sc3:
        missing_fields.append("scenes")
    if missing_fields:
        raise SystemExit(
            "step3-trace missing previous-step outputs: " + ", ".join(missing_fields) + "."
        )

    return u3, a3, c3, m3, cm3, da3, ax3, sc3


def _run_until_step3_from_input(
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
) -> Tuple[
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    ConflictRealitySliceMatrix,
    List[CharacterMatrixRole],
    List[DependencyArrow],
    List[SceneConflictAxis],
    List[SceneMatrixRow],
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

    return a1.analysis, a1.card, a1.matrix, a2.character_matrix, a2.dependency_arrows, a3.axes, a3.scenes


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 4 causal chain and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step3 trace.")
    parser.add_argument("--step1-trace", type=str, default=None, help="Path to Step1 trace (04_trace.json).")
    parser.add_argument("--step2-trace", type=str, default=None, help="Path to Step2 trace (06_trace.json).")
    parser.add_argument(
        "--step3-trace",
        type=str,
        default=None,
        help="Path to Step3 trace (04_trace.json, must include Step1/Step2/Step3 fields).",
    )
    parser.add_argument("--out-root", type=str, default="tmp/step4", help="Tmp root or step root.")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2, help="Step4 retries when self-check fails.")

    parser.add_argument("--slot-min", type=int, default=6, help="Used only when Step2 is run from input.")
    parser.add_argument("--slot-max", type=int, default=10, help="Used only when Step2 is run from input.")
    parser.add_argument("--step2-max-retries", type=int, default=2, help="Used only when Step2 is run from input.")
    parser.add_argument("--axes-min", type=int, default=6, help="Used only when Step3 is run from input.")
    parser.add_argument("--axes-max", type=int, default=12, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-min", type=int, default=8, help="Used only when Step3 is run from input.")
    parser.add_argument("--scenes-max", type=int, default=15, help="Used only when Step3 is run from input.")
    parser.add_argument("--step3-max-retries", type=int, default=2, help="Used only when Step3 is run from input.")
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
    tmp_id_hint = None

    if user_input:
        analysis, card, conflict_matrix, character_matrix, dependency_arrows, axes, scenes = _run_until_step3_from_input(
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
        )
    else:
        step1_payload = None
        step2_payload = None
        step3_payload = None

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
        else:
            latest = _find_latest_trace(Path("tmp/step3"), "04_trace.json")
            if latest is None:
                raise SystemExit("No Step3 trace found. Provide user_input or --step3-trace.")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest)
            step3_payload = _load_step3_trace(latest)

        merged = _merge_previous_outputs(
            step1_payload=step1_payload,
            step2_payload=step2_payload,
            step3_payload=step3_payload,
        )
        user_input, analysis, card, conflict_matrix, character_matrix, dependency_arrows, axes, scenes = merged

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step4",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage4CausalityPipeline()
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
        print(f"[Step4] attempt {attempt + 1} failed; retry suggestions: {revision_notes}")

    out_cards = run_dir / "01_scene_causal_cards.md"
    out_types = run_dir / "02_causal_type_table.md"
    out_hooks = run_dir / "03_hooks_and_needs.md"
    out_edges = run_dir / "04_candidate_edges.md"
    out_main = run_dir / "05_main_chain.md"
    out_sub = run_dir / "06_subline_reflow.md"
    out_weak = run_dir / "07_weak_edges.md"
    out_check = run_dir / "08_self_check.json"
    out_trace = run_dir / "09_trace.json"
    out_retry = run_dir / "10_retry_report.json"

    _write_text(out_cards, _render_cards_md(artifacts.causal_cards))
    _write_text(out_types, _render_type_table_md(artifacts.causal_type_table))
    _write_text(out_hooks, _render_hooks_md(artifacts.hooks))
    _write_text(out_edges, _render_edges_md(artifacts.candidate_edges))
    _write_text(out_main, _render_main_chain_md(artifacts.main_chain, artifacts.node_table, artifacts.candidate_edges))
    _write_text(out_sub, _render_subline_md(artifacts.subline_reflows))
    _write_text(out_weak, _render_weak_edges_md(artifacts.weak_edges))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_cards, out_types, out_hooks, out_edges, out_main, out_sub, out_weak, out_check, out_trace, out_retry])


if __name__ == "__main__":
    main()
