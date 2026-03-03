"""
Run Stage 10 scene-writing skeleton cards and write artifacts to `tmp/`.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path
import sys
from typing import Dict, Iterable, List, Optional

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
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    SegmentExpressionStrategyRow,
    Step10PressureTestReport,
    SublineReflow,
    ThemeCouplingNote,
)
from src.script_generator import (
    Stage10SceneWritingPipeline,
    Stage5PressurePipeline,
    Stage6InformationReleasePipeline,
    Stage7EmotionTemperaturePipeline,
    Stage8CouplingCalibrationPipeline,
    Stage9ExpressionSystemPipeline,
)

from run_step9 import (
    Step8Bundle,
    _find_latest_trace,
    _load_step8_trace,
    _run_until_step8_from_input,
)
from tmp_run_layout import build_step_run_dir, extract_tmp_id_from_path


@dataclass
class Step9Bundle:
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
    cognitive_objects: List[CognitiveObjectEntry]
    kips: List[InformationKIP]
    kip_question_map: List[KIPQuestionMapRow]
    information_release_table: List[InformationReleaseRow]
    mislead_overturn_map: List[MisleadOverturnRow]
    emotion_rows: List[SceneEmotionTemperatureRow]
    curve_plan: EmotionTemperatureCurvePlan
    scene_overview_matrix: List[SceneOverviewMatrixRow]
    peak_alignment_report: Optional[PeakAlignmentReport]
    high_pressure_load_fixes: List[HighPressureLoadFixEntry]
    retreat_emotion_sync_records: List[RetreatEmotionSyncEntry]
    info_misalignment_design: List[InfoMisalignmentDesignEntry]
    theme_coupling_notes: List[ThemeCouplingNote]
    climax_structure_confirmation: Optional[ClimaxStructureConfirmation]
    global_expression_rules: Optional[GlobalExpressionRules]
    segment_expression_strategies: List[SegmentExpressionStrategyRow]
    scene_expression_sheets: List[SceneExpressionSheetRow]
    consistency_report: Optional[ExpressionConsistencyReport]


STEP_NAME_MAP: Dict[int, str] = {
    5: "Step5 压力结构蓝图",
    6: "Step6 信息释放表",
    7: "Step7 情绪温度曲线",
    8: "Step8 场景耦合校准",
    9: "Step9 表达系统定义",
    10: "Step10 场景骨架与压力测试",
}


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


def _scene_ids(rows: Iterable[object], *, flag_attr: str) -> List[str]:
    scene_ids: List[str] = []
    for row in rows:
        if not bool(getattr(row, flag_attr, False)):
            continue
        scene_id = str(getattr(row, "scene_id", "")).strip()
        if scene_id:
            scene_ids.append(scene_id)
    return _unique_strings(scene_ids)


def _scene_scope_hint(scene_ids: List[str], *, fallback: str) -> str:
    return f"重点场景：{', '.join(scene_ids)}" if scene_ids else fallback


def _infer_target_step_from_text(text: str) -> int:
    normalized = str(text or "").strip().lower()
    if not normalized:
        return 10

    explicit_markers = [
        (10, ["step10", "step 10"]),
        (9, ["step9", "step 9"]),
        (8, ["step8", "step 8"]),
        (7, ["step7", "step 7"]),
        (6, ["step6", "step 6"]),
        (5, ["step5", "step 5"]),
    ]
    for step, markers in explicit_markers:
        if any(marker in normalized for marker in markers):
            return step

    keywords = [
        (5, ["强度", "不可逆", "退路", "高潮", "aftershock", "collapse", "climax"]),
        (6, ["信息", "解释", "揭露", "证据", "kip", "expository", "overload", "duplicate"]),
        (7, ["情绪", "高温", "麻木", "共情", "温度", "dilution", "empathy", "numb"]),
        (8, ["峰值", "耦合", "同步", "总览", "假高潮", "peak", "calibration", "alignment"]),
        (9, ["说教", "对白", "表达", "载体", "留白", "theme action", "preachy"]),
        (10, ["输入头", "三步行动", "硬选择", "骨架", "chain report"]),
    ]
    for step, words in keywords:
        if any(word in normalized for word in words):
            return step
    return 10


def _append_remediation_action(
    actions: List[dict],
    *,
    issue_key: str,
    trigger: str,
    target_step: int,
    modification: str,
    source: str,
) -> None:
    key = (target_step, issue_key, modification.strip())
    if not modification.strip():
        return
    for action in actions:
        if (action["target_step"], action["issue_key"], action["modification"]) == key:
            return
    actions.append(
        {
            "issue_key": issue_key,
            "trigger": trigger,
            "target_step": target_step,
            "target_step_name": STEP_NAME_MAP.get(target_step, f"Step{target_step}"),
            "modification": modification.strip(),
            "source": source,
        }
    )


def _build_remediation_plan(
    *,
    skeleton_check,
    pressure_check,
    pressure_report: Optional[Step10PressureTestReport],
) -> List[dict]:
    actions: List[dict] = []

    if pressure_report is not None:
        info_overload_scenes = _scene_ids(
            pressure_report.information_rows, flag_attr="high_pressure_overload"
        )
        duplicate_reveal_scenes = _scene_ids(
            pressure_report.information_rows, flag_attr="duplicate_reveal"
        )
        expository_scenes = _scene_ids(
            pressure_report.information_rows, flag_attr="has_expository_block"
        )
        dialogue_dilution_scenes = _scene_ids(
            pressure_report.emotion_rows, flag_attr="dialogue_dilution_risk"
        )
        numbness_scenes = _scene_ids(
            pressure_report.emotion_rows, flag_attr="numbness_risk"
        )
        preachy_scenes = _scene_ids(
            pressure_report.theme_rows, flag_attr="preachy_dialogue_risk"
        )
        weak_theme_action_scenes = [
            str(row.scene_id).strip()
            for row in pressure_report.theme_rows
            if not bool(row.action_expressed_theme) and str(row.scene_id).strip()
        ]
        weak_theme_action_scenes = _unique_strings(weak_theme_action_scenes)

        if pressure_report.has_mid_section_collapse:
            _append_remediation_action(
                actions,
                issue_key="mid_section_collapse",
                trigger="pressure_report.has_mid_section_collapse=true",
                target_step=5,
                modification=(
                    "在 Step5 重算中段场景强度与退路收缩，补一个“资源/制度不可逆节点”，"
                    "确保中段不回落并在曲线图中连续上升。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_early_climax:
            _append_remediation_action(
                actions,
                issue_key="early_climax",
                trigger="pressure_report.has_early_climax=true",
                target_step=5,
                modification=(
                    "在 Step5 调整峰值位置：将当前峰值前置场景降级为“假高潮”，把终局峰值推迟到末段，"
                    "同步提高后段不可逆代价。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_post_climax_no_aftershock:
            _append_remediation_action(
                actions,
                issue_key="post_climax_no_aftershock",
                trigger="pressure_report.has_post_climax_no_aftershock=true",
                target_step=5,
                modification=(
                    "在 Step5 增加高潮后余震节点（债务追偿/制度执行/关系断裂），"
                    "避免高潮后立即泄压。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_expository_segments:
            _append_remediation_action(
                actions,
                issue_key="expository_segments",
                trigger="pressure_report.has_expository_segments=true",
                target_step=6,
                modification=(
                    "在 Step6 将解释段改为行动证据或代价落地；"
                    f"{_scene_scope_hint(expository_scenes, fallback='重点场景：高压解释段')} 每场最多保留一个解释锚点。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_high_pressure_info_overload:
            _append_remediation_action(
                actions,
                issue_key="high_pressure_info_overload",
                trigger="pressure_report.has_high_pressure_info_overload=true",
                target_step=6,
                modification=(
                    "在 Step6 对高压场执行“单场单主证据”裁剪，拆掉并发说明；"
                    f"{_scene_scope_hint(info_overload_scenes, fallback='重点场景：主链高压场')} 仅保留一条会改变选择空间的信息。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_duplicate_revelations:
            _append_remediation_action(
                actions,
                issue_key="duplicate_revelations",
                trigger="pressure_report.has_duplicate_revelations=true",
                target_step=6,
                modification=(
                    "在 Step6 重排 KIP：重复揭露改为“前置提示 + 后置推翻”两段式，"
                    f"{_scene_scope_hint(duplicate_reveal_scenes, fallback='重点场景：重复揭露段')} 每场信息功能必须不同。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_dialogue_dilution:
            _append_remediation_action(
                actions,
                issue_key="dialogue_dilution",
                trigger="pressure_report.has_dialogue_dilution=true",
                target_step=7,
                modification=(
                    "在 Step7 降低对白承载比例，改用停顿、空间压迫和动作升级表达情绪；"
                    f"{_scene_scope_hint(dialogue_dilution_scenes, fallback='重点场景：对白冲淡段')} 需补“动作化情绪证据”。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_continuous_high_temp_numbness:
            _append_remediation_action(
                actions,
                issue_key="continuous_high_temp_numbness",
                trigger="pressure_report.has_continuous_high_temp_numbness=true",
                target_step=7,
                modification=(
                    "在 Step7 对连续高温段插入冷缓冲并标注释放目标，"
                    f"{_scene_scope_hint(numbness_scenes, fallback='重点场景：高温连续段')} 至少插入一场低温高同理停顿。"
                ),
                source="pressure_report",
            )
        if not pressure_report.empathy_peak_holdable:
            _append_remediation_action(
                actions,
                issue_key="empathy_peak_not_holdable",
                trigger="pressure_report.empathy_peak_holdable=false",
                target_step=7,
                modification=(
                    "在 Step7 重写共情峰值场景的停驻设计（删解释、加脆弱动作、延长留白），"
                    "确保峰值后观众情绪不被信息打断。"
                ),
                source="pressure_report",
            )
        if not pressure_report.theme_action_expression_ok:
            _append_remediation_action(
                actions,
                issue_key="theme_action_expression_not_ok",
                trigger="pressure_report.theme_action_expression_ok=false",
                target_step=9,
                modification=(
                    "在 Step9 把主题表达改为“动作+代价”语法，移除观点口播，"
                    f"{_scene_scope_hint(weak_theme_action_scenes, fallback='重点场景：主题表达薄弱段')} 必须给出可见代价。"
                ),
                source="pressure_report",
            )
        if pressure_report.has_preachy_dialogue:
            _append_remediation_action(
                actions,
                issue_key="preachy_dialogue",
                trigger="pressure_report.has_preachy_dialogue=true",
                target_step=9,
                modification=(
                    "在 Step9 清理说教句，改成命令式短语+镜头动作表达；"
                    f"{_scene_scope_hint(preachy_scenes, fallback='重点场景：说教对白段')} 对白仅保留施压/交换/伪装功能。"
                ),
                source="pressure_report",
            )
        if not pressure_report.ending_rewrites_opening:
            _append_remediation_action(
                actions,
                issue_key="ending_not_rewriting_opening",
                trigger="pressure_report.ending_rewrites_opening=false",
                target_step=8,
                modification=(
                    "在 Step8 重新校准闭环节点，明确“开场假设 -> 终局重写”的回声关系，"
                    "并把闭环差异落到场景总览矩阵的主题列。"
                ),
                source="pressure_report",
            )

        for idx, note in enumerate(pressure_report.mandatory_fix_actions or [], start=1):
            target_step = _infer_target_step_from_text(note)
            _append_remediation_action(
                actions,
                issue_key=f"mandatory_fix_{idx}",
                trigger="pressure_report.mandatory_fix_actions",
                target_step=target_step,
                modification=f"在 {STEP_NAME_MAP.get(target_step, f'Step{target_step}')} 执行：{str(note).strip()}",
                source="pressure_report.mandatory_fix_actions",
            )

    for idx, note in enumerate(getattr(pressure_check, "retry_suggestions", []) or [], start=1):
        target_step = _infer_target_step_from_text(note)
        _append_remediation_action(
            actions,
            issue_key=f"pressure_retry_{idx}",
            trigger="pressure_self_check.retry_suggestions",
            target_step=target_step,
            modification=f"在 {STEP_NAME_MAP.get(target_step, f'Step{target_step}')} 执行：{str(note).strip()}",
            source="pressure_self_check.retry_suggestions",
        )

    for idx, note in enumerate(getattr(skeleton_check, "retry_suggestions", []) or [], start=1):
        target_step = _infer_target_step_from_text(note)
        _append_remediation_action(
            actions,
            issue_key=f"skeleton_retry_{idx}",
            trigger="self_check.retry_suggestions",
            target_step=target_step,
            modification=f"在 {STEP_NAME_MAP.get(target_step, f'Step{target_step}')} 执行：{str(note).strip()}",
            source="self_check.retry_suggestions",
        )

    ordered_actions = sorted(actions, key=lambda x: (int(x["target_step"]), str(x["issue_key"])))
    for idx, action in enumerate(ordered_actions, start=1):
        action["action_id"] = f"A{idx:02d}"
    return ordered_actions


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _md_safe(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


def _render_scene_cards_md(rows: List[SceneSkeletonCard]) -> str:
    lines = ["# Step10《场景骨架卡》", ""]
    if not rows:
        return "\n".join(lines + ["- 未生成有效场景骨架卡。", ""])

    for row in rows:
        lines.extend(
            [
                f"## {row.scene_id} {row.scene_title}",
                "",
                "### 输入信息",
                f"- 因果链位置：{row.chain_position}",
                f"- 上一场后果：{row.previous_consequence}",
                f"- 本场需求：{row.required_need}",
                f"- 强度等级：{row.intensity_level}",
                f"- 情绪温度：{row.emotion_temperature}（{row.emotion_direction.value} -> {row.emotion_target}）",
                f"- 信息释放：{row.kip_reference} / {row.information_carrier}",
                f"- 主题功能：{row.theme_function}",
                f"- 表达优先：{row.expression_priority}",
                "",
                "### 骨架步骤",
                f"- 观众任务：{row.audience_task}",
                f"- 结构任务：{row.structure_task}",
                f"- 进场状态：{row.entry_state}",
                f"- 空间权力：{row.space_power}",
                f"- A目标/不可替代性：{row.a_goal_irreplaceability}",
                f"- B目标：{row.b_goal}",
                f"- 触发器：{row.trigger}",
                "- 三步行动：",
                f"  - 试探：{row.action_probe}",
                f"  - 越界：{row.action_escalation}",
                f"  - 不可回头/撤退：{row.action_no_return_or_retreat}",
                f"- 关键选择：{row.key_choice}",
                f"  - 选项A：{row.option_a}（代价：{row.cost_a}）",
                f"  - 选项B：{row.option_b}（代价：{row.cost_b}）",
                f"- 信息呈现：{row.information_presentation}",
                f"- 结果：{row.result}",
                f"- 代价：{row.cost}",
                f"- 结尾钩子：{row.ending_hook}",
                f"- 下一场必须处理：{row.next_scene_mandatory_need}",
                f"- 强度上升：{'是' if row.intensity_up else '否'} / 退路减少：{'是' if row.retreat_down else '否'}",
                f"- 留白点：{row.blank_point}（功能：{row.blank_function.value}）",
                f"- 标注：信息={row.marker_info} / 情绪={row.marker_emotion} / 主题={row.marker_theme}",
                "",
            ]
        )
    return "\n".join(lines)


def _render_chain_report_md(report: Optional[SceneSkeletonChainReport]) -> str:
    lines = ["# Step10《全片串联校验》", ""]
    if report is None:
        return "\n".join(lines + ["- 未生成有效全片串联校验报告。", ""])

    lines.extend(
        [
            "## A. 因果钩子检查",
            report.causal_hook_check,
            "",
            "## B. 强度/退路同步检查",
            report.intensity_retreat_check,
            "",
            "## C. 信息负载检查",
            report.information_load_check,
            "",
            "## D. 情绪节奏检查",
            report.emotion_rhythm_check,
            "",
            "## 关键风险",
        ]
    )
    lines.extend([f"- {x}" for x in report.key_risks] if report.key_risks else ["- 无"])
    lines.extend(["", "## 修复动作"])
    lines.extend([f"- {x}" for x in report.fix_actions] if report.fix_actions else ["- 无"])
    lines.append("")
    return "\n".join(lines)


def _render_pressure_test_report_md(report: Optional[Step10PressureTestReport]) -> str:
    lines = ["# Step10《结构压力测试》", ""]
    if report is None:
        return "\n".join(lines + ["- 未生成有效压力测试报告。", ""])

    lines.extend(
        [
            "## Step1 强度曲线重跑",
            "| 场景 | 强度 | 不可逆 | 退路减少 | 风险说明 |",
            "|---|---:|---:|---|---|",
        ]
    )
    for row in report.intensity_rows:
        lines.append(
            f"| {row.scene_id} | {row.intensity_level} | {row.irreversibility_level} | {'是' if row.retreat_reduced else '否'} | {_md_safe(row.curve_risk_note)} |"
        )
    lines.extend(
        [
            "",
            f"- 中段塌陷：{'是' if report.has_mid_section_collapse else '否'}",
            f"- 提前高潮：{'是' if report.has_early_climax else '否'}",
            f"- 高潮后无余震：{'是' if report.has_post_climax_no_aftershock else '否'}",
            "",
            "## Step2 情绪温度曲线重跑",
            "| 场景 | 温度 | 方向 | 对白冲淡风险 | 麻木风险 | 共情停驻力 | 说明 |",
            "|---|---:|---|---|---|---:|---|",
        ]
    )
    for row in report.emotion_rows:
        lines.append(
            f"| {row.scene_id} | {row.emotion_temperature} | {row.emotion_direction.value} | {'是' if row.dialogue_dilution_risk else '否'} | {'是' if row.numbness_risk else '否'} | {row.empathy_hold_strength} | {_md_safe(row.note)} |"
        )
    lines.extend(
        [
            "",
            f"- 存在对白冲淡：{'是' if report.has_dialogue_dilution else '否'}",
            f"- 存在连续高温麻木段：{'是' if report.has_continuous_high_temp_numbness else '否'}",
            f"- 共情峰值场景：{report.empathy_peak_scene}",
            f"- 共情峰值可停驻：{'是' if report.empathy_peak_holdable else '否'}",
            "",
            "## Step3 信息释放表重跑",
            "| 场景 | 解释段 | 高压超载 | 重复揭露 | 说明 |",
            "|---|---|---|---|---|",
        ]
    )
    for row in report.information_rows:
        lines.append(
            f"| {row.scene_id} | {'是' if row.has_expository_block else '否'} | {'是' if row.high_pressure_overload else '否'} | {'是' if row.duplicate_reveal else '否'} | {_md_safe(row.note)} |"
        )
    lines.extend(
        [
            "",
            f"- 存在解释性段落：{'是' if report.has_expository_segments else '否'}",
            f"- 高强度场景信息超载：{'是' if report.has_high_pressure_info_overload else '否'}",
            f"- 存在重复揭露：{'是' if report.has_duplicate_revelations else '否'}",
            "",
            "## Step4 主题映射重跑",
            "| 场景 | 行动表达主题 | 说教对白风险 | 说明 |",
            "|---|---|---|---|",
        ]
    )
    for row in report.theme_rows:
        lines.append(
            f"| {row.scene_id} | {'是' if row.action_expressed_theme else '否'} | {'是' if row.preachy_dialogue_risk else '否'} | {_md_safe(row.note)} |"
        )
    lines.extend(
        [
            "",
            f"- 主题以行动表达（总体）：{'是' if report.theme_action_expression_ok else '否'}",
            f"- 存在说教对白：{'是' if report.has_preachy_dialogue else '否'}",
            f"- 结尾重写开头：{'是' if report.ending_rewrites_opening else '否'}",
            "",
            "## 总结",
            f"- 结构变形风险：{report.overall_deformation_risk}",
            "- 强制修复动作：",
        ]
    )
    lines.extend([f"- {x}" for x in report.mandatory_fix_actions] if report.mandatory_fix_actions else ["- 无"])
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


def _load_step9_trace(path: Path) -> Step9Bundle:
    data = json.loads(path.read_text(encoding="utf-8"))
    peak_raw = data.get("peak_alignment_report")
    climax_raw = data.get("climax_structure_confirmation")
    global_rules_raw = data.get("global_expression_rules")
    consistency_raw = data.get("consistency_report")
    return Step9Bundle(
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
        global_expression_rules=GlobalExpressionRules(**global_rules_raw) if isinstance(global_rules_raw, dict) else None,
        segment_expression_strategies=[SegmentExpressionStrategyRow(**x) for x in (data.get("segment_expression_strategies") or [])],
        scene_expression_sheets=[SceneExpressionSheetRow(**x) for x in (data.get("scene_expression_sheets") or [])],
        consistency_report=ExpressionConsistencyReport(**consistency_raw) if isinstance(consistency_raw, dict) else None,
    )


def _run_step9_from_step8_bundle(bundle: Step8Bundle, *, max_retries: int) -> Step9Bundle:
    pipeline = Stage9ExpressionSystemPipeline()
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
            revision_notes=revision_notes,
        )
        if artifacts.self_check.passed:
            break
        revision_notes = list(artifacts.self_check.retry_suggestions)

    return _bundle_from_step9_artifacts(artifacts)


def _bundle_from_step9_artifacts(artifacts) -> Step9Bundle:
    return Step9Bundle(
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
        global_expression_rules=artifacts.global_expression_rules,
        segment_expression_strategies=list(artifacts.segment_expression_strategies),
        scene_expression_sheets=list(artifacts.scene_expression_sheets),
        consistency_report=artifacts.consistency_report,
    )


def _run_step5_with_retries(
    bundle: Step9Bundle,
    *,
    seed_notes: List[str],
    max_retries: int,
):
    pipeline = Stage5PressurePipeline()
    revision_notes = _unique_strings(seed_notes)
    attempts: List[dict] = []
    artifacts = None

    for attempt in range(max(0, int(max_retries)) + 1):
        used_notes = list(revision_notes)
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
            revision_notes=used_notes,
        )
        check = artifacts.self_check
        attempts.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "revision_notes_used": used_notes,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(check.retry_suggestions)

    updated_bundle = replace(
        bundle,
        intensity_rows=list(artifacts.intensity_rows),
        retreat_map=list(artifacts.retreat_map),
        irreversible_nodes=list(artifacts.irreversible_nodes),
        rhythm_plan=artifacts.rhythm_plan,
        amplifier_log=list(artifacts.amplifier_log),
        emotion_map=list(artifacts.emotion_map),
    )
    return updated_bundle, attempts


def _run_step6_with_retries(
    bundle: Step9Bundle,
    *,
    seed_notes: List[str],
    max_retries: int,
):
    pipeline = Stage6InformationReleasePipeline()
    revision_notes = _unique_strings(seed_notes)
    attempts: List[dict] = []
    artifacts = None

    for attempt in range(max(0, int(max_retries)) + 1):
        used_notes = list(revision_notes)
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
            revision_notes=used_notes,
        )
        check = artifacts.self_check
        attempts.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "revision_notes_used": used_notes,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(check.retry_suggestions)

    updated_bundle = replace(
        bundle,
        cognitive_objects=list(artifacts.cognitive_objects),
        kips=list(artifacts.kips),
        kip_question_map=list(artifacts.kip_question_map),
        information_release_table=list(artifacts.information_release_table),
        mislead_overturn_map=list(artifacts.mislead_overturn_map),
    )
    return updated_bundle, attempts


def _run_step7_with_retries(
    bundle: Step9Bundle,
    *,
    seed_notes: List[str],
    max_retries: int,
):
    pipeline = Stage7EmotionTemperaturePipeline()
    revision_notes = _unique_strings(seed_notes)
    attempts: List[dict] = []
    artifacts = None

    for attempt in range(max(0, int(max_retries)) + 1):
        used_notes = list(revision_notes)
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
            revision_notes=used_notes,
        )
        check = artifacts.self_check
        attempts.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "revision_notes_used": used_notes,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(check.retry_suggestions)

    updated_bundle = replace(
        bundle,
        emotion_rows=list(artifacts.emotion_rows),
        curve_plan=artifacts.curve_plan,
    )
    return updated_bundle, attempts


def _run_step8_with_retries(
    bundle: Step9Bundle,
    *,
    seed_notes: List[str],
    max_retries: int,
):
    pipeline = Stage8CouplingCalibrationPipeline()
    revision_notes = _unique_strings(seed_notes)
    attempts: List[dict] = []
    artifacts = None

    for attempt in range(max(0, int(max_retries)) + 1):
        used_notes = list(revision_notes)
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
            revision_notes=used_notes,
        )
        check = artifacts.self_check
        attempts.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "revision_notes_used": used_notes,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(check.retry_suggestions)

    updated_bundle = replace(
        bundle,
        scene_overview_matrix=list(artifacts.scene_overview_matrix),
        peak_alignment_report=artifacts.peak_alignment_report,
        high_pressure_load_fixes=list(artifacts.high_pressure_load_fixes),
        retreat_emotion_sync_records=list(artifacts.retreat_emotion_sync_records),
        info_misalignment_design=list(artifacts.info_misalignment_design),
        theme_coupling_notes=list(artifacts.theme_coupling_notes),
        climax_structure_confirmation=artifacts.climax_structure_confirmation,
    )
    return updated_bundle, attempts


def _run_step9_with_retries(
    bundle: Step9Bundle,
    *,
    seed_notes: List[str],
    max_retries: int,
):
    pipeline = Stage9ExpressionSystemPipeline()
    revision_notes = _unique_strings(seed_notes)
    attempts: List[dict] = []
    artifacts = None

    for attempt in range(max(0, int(max_retries)) + 1):
        used_notes = list(revision_notes)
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
            revision_notes=used_notes,
        )
        check = artifacts.self_check
        attempts.append(
            {
                "attempt": attempt + 1,
                "passed": bool(check.passed),
                "revision_notes_used": used_notes,
                "notes": list(check.notes),
                "retry_suggestions": list(check.retry_suggestions),
            }
        )
        if check.passed:
            break
        revision_notes = _unique_strings(check.retry_suggestions)

    return _bundle_from_step9_artifacts(artifacts), attempts


def _step_revision_notes_from_plan(remediation_plan: List[dict]) -> Dict[int, List[str]]:
    grouped: Dict[int, List[str]] = {}
    for action in remediation_plan:
        step = int(action.get("target_step", 10))
        if step < 5 or step > 9:
            continue
        grouped.setdefault(step, [])
        grouped[step].append(str(action.get("modification", "")).strip())

    return {step: _unique_strings(notes) for step, notes in grouped.items()}


def _build_next_step10_revision_notes(
    *,
    combined_retry_suggestions: List[str],
    remediation_plan: List[dict],
    executed_step_reruns: List[dict],
) -> List[str]:
    step10_action_notes = [
        str(action.get("modification", "")).strip()
        for action in remediation_plan
        if int(action.get("target_step", 10)) == 10
    ]
    upstream_steps = [
        f"Step{int(item.get('step'))}"
        for item in executed_step_reruns
        if bool(item.get("final_passed", False))
    ]
    notes: List[str] = []
    if upstream_steps:
        notes.append(
            "已按修复建议重跑上游步骤："
            + " -> ".join(_unique_strings(upstream_steps))
            + "，请基于新产物重新生成 Step10。"
        )
    notes.extend(step10_action_notes)

    inferred_step10 = [
        s for s in combined_retry_suggestions if _infer_target_step_from_text(s) == 10
    ]
    notes.extend(inferred_step10)
    if not notes:
        notes.extend(combined_retry_suggestions)
    return _unique_strings(notes)


def _execute_targeted_reruns(
    *,
    bundle: Step9Bundle,
    step_revision_notes: Dict[int, List[str]],
    args,
) -> tuple[Step9Bundle, List[dict]]:
    if not step_revision_notes:
        return bundle, []

    run_order_start = min(step_revision_notes.keys())
    run_order = list(range(run_order_start, 10))
    records: List[dict] = []
    current_bundle = bundle

    for step in run_order:
        requested = step in step_revision_notes
        notes = list(step_revision_notes.get(step, []))
        if not notes and step > run_order_start:
            notes = [f"承接 Step{step - 1} 修复结果，重建 Step{step} 以保持链路一致。"]

        try:
            if step == 5:
                current_bundle, attempts = _run_step5_with_retries(
                    current_bundle,
                    seed_notes=notes,
                    max_retries=args.step5_max_retries,
                )
            elif step == 6:
                current_bundle, attempts = _run_step6_with_retries(
                    current_bundle,
                    seed_notes=notes,
                    max_retries=args.step6_max_retries,
                )
            elif step == 7:
                current_bundle, attempts = _run_step7_with_retries(
                    current_bundle,
                    seed_notes=notes,
                    max_retries=args.step7_max_retries,
                )
            elif step == 8:
                current_bundle, attempts = _run_step8_with_retries(
                    current_bundle,
                    seed_notes=notes,
                    max_retries=args.step8_max_retries,
                )
            elif step == 9:
                current_bundle, attempts = _run_step9_with_retries(
                    current_bundle,
                    seed_notes=notes,
                    max_retries=args.step9_max_retries,
                )
            else:
                continue

            final_passed = bool(attempts[-1]["passed"]) if attempts else False
            records.append(
                {
                    "step": step,
                    "step_name": STEP_NAME_MAP.get(step, f"Step{step}"),
                    "requested_by_plan": requested,
                    "triggered_by_dependency": not requested,
                    "revision_notes": notes,
                    "attempts": attempts,
                    "final_passed": final_passed,
                }
            )
            if not final_passed:
                break
        except Exception as exc:
            records.append(
                {
                    "step": step,
                    "step_name": STEP_NAME_MAP.get(step, f"Step{step}"),
                    "requested_by_plan": requested,
                    "triggered_by_dependency": not requested,
                    "revision_notes": notes,
                    "attempts": [],
                    "final_passed": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            break

    return current_bundle, records


def _remediation_plan_payload(attempt_records: List[dict]) -> dict:
    attempts: List[dict] = []
    for record in attempt_records:
        attempts.append(
            {
                "attempt": record.get("attempt"),
                "passed": record.get("passed"),
                "remediation_plan": record.get("remediation_plan", []),
                "executed_step_reruns": record.get("executed_step_reruns", []),
                "bundle_updated": bool(record.get("bundle_updated", False)),
            }
        )
    return {"attempts": attempts}


def _validate_step9_bundle(bundle: Step9Bundle) -> None:
    missing: List[str] = []
    if not bundle.scenes:
        missing.append("scenes")
    if not bundle.main_chain:
        missing.append("main_chain")
    if not bundle.hooks:
        missing.append("hooks")
    if not bundle.intensity_rows:
        missing.append("intensity_rows")
    if not bundle.information_release_table:
        missing.append("information_release_table")
    if not bundle.emotion_rows:
        missing.append("emotion_rows")
    if not bundle.scene_overview_matrix:
        missing.append("scene_overview_matrix")
    if bundle.global_expression_rules is None:
        missing.append("global_expression_rules")
    if not bundle.scene_expression_sheets:
        missing.append("scene_expression_sheets")
    if missing:
        raise SystemExit("step10 inputs missing required fields: " + ", ".join(missing) + ".")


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
        "scene_skeleton_cards": [x.model_dump(mode="json") for x in artifacts.scene_skeleton_cards],
        "chain_check_report": artifacts.chain_check_report.model_dump(mode="json") if artifacts.chain_check_report else None,
        "pressure_test_report": artifacts.pressure_test_report.model_dump(mode="json") if artifacts.pressure_test_report else None,
        "self_check": artifacts.self_check.model_dump(mode="json"),
        "pressure_self_check": artifacts.pressure_self_check.model_dump(mode="json"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Stage 10 scene-writing skeleton cards and write artifacts to tmp/.")
    parser.add_argument("user_input", nargs="?", help="User prompt. If omitted, load latest Step9 trace.")
    parser.add_argument("--step8-trace", type=str, default=None, help="Path to Step8 trace (09_trace.json).")
    parser.add_argument("--step9-trace", type=str, default=None, help="Path to Step9 trace (06_trace.json).")
    parser.add_argument("--out-root", type=str, default="tmp/step10")
    parser.add_argument("--tmp-id", type=str, default=None, help="26-char mixed-case alphanumeric tmp id.")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--step9-max-retries", type=int, default=1)
    parser.add_argument("--disable-auto-revise", action="store_true", help="Disable automatic revision-and-rerun when self-check fails.")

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

    user_input = (args.user_input or "").strip()
    bundle: Optional[Step9Bundle] = None
    tmp_id_hint = None

    if user_input:
        step8_bundle = _run_until_step8_from_input(user_input, args)
        bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)
    else:
        if args.step9_trace:
            p9 = Path(args.step9_trace).expanduser().resolve()
            if not p9.exists():
                raise SystemExit(f"Step9 trace not found: {p9}")
            tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p9)
            bundle = _load_step9_trace(p9)
        else:
            latest9 = _find_latest_trace(Path("tmp/step9"), "06_trace.json")
            if latest9 is not None:
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest9)
                bundle = _load_step9_trace(latest9)

        if bundle is None:
            if args.step8_trace:
                p8 = Path(args.step8_trace).expanduser().resolve()
                if not p8.exists():
                    raise SystemExit(f"Step8 trace not found: {p8}")
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(p8)
                step8_bundle = _load_step8_trace(p8)
            else:
                latest8 = _find_latest_trace(Path("tmp/step8"), "09_trace.json")
                if latest8 is None:
                    raise SystemExit("No Step9/Step8 trace found. Provide user_input or --step9-trace.")
                tmp_id_hint = tmp_id_hint or extract_tmp_id_from_path(latest8)
                step8_bundle = _load_step8_trace(latest8)
            bundle = _run_step9_from_step8_bundle(step8_bundle, max_retries=args.step9_max_retries)

    _validate_step9_bundle(bundle)

    run_dir, tmp_id = build_step_run_dir(
        out_root=args.out_root,
        step_name="step10",
        tmp_id=args.tmp_id,
        tmp_id_hint=tmp_id_hint,
    )

    pipeline = Stage10SceneWritingPipeline()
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
            revision_notes=revision_notes,
        )
        skeleton_check = artifacts.self_check
        pressure_check = artifacts.pressure_self_check
        combined_passed = bool(skeleton_check.passed and pressure_check.passed)
        combined_notes = list(skeleton_check.notes) + list(pressure_check.notes)
        combined_retry_suggestions = _unique_strings(
            list(skeleton_check.retry_suggestions) + list(pressure_check.retry_suggestions)
        )

        remediation_plan: List[dict] = []
        executed_step_reruns: List[dict] = []
        bundle_updated = False
        upstream_rerun_failed = False

        if (not combined_passed) and (not args.disable_auto_revise):
            remediation_plan = _build_remediation_plan(
                skeleton_check=skeleton_check,
                pressure_check=pressure_check,
                pressure_report=artifacts.pressure_test_report,
            )
            step_revision_notes = _step_revision_notes_from_plan(remediation_plan)
            if step_revision_notes:
                bundle, executed_step_reruns = _execute_targeted_reruns(
                    bundle=bundle,
                    step_revision_notes=step_revision_notes,
                    args=args,
                )
                bundle_updated = bool(executed_step_reruns)
                upstream_rerun_failed = any(
                    not bool(item.get("final_passed", False)) for item in executed_step_reruns
                )
                if bundle_updated and not upstream_rerun_failed:
                    _validate_step9_bundle(bundle)

            revision_notes = _build_next_step10_revision_notes(
                combined_retry_suggestions=combined_retry_suggestions,
                remediation_plan=remediation_plan,
                executed_step_reruns=executed_step_reruns,
            )

        attempt_records.append(
            {
                "attempt": attempt + 1,
                "passed": combined_passed,
                "skeleton_passed": skeleton_check.passed,
                "pressure_passed": pressure_check.passed,
                "auto_revise_enabled": not args.disable_auto_revise,
                "notes": combined_notes,
                "retry_suggestions": combined_retry_suggestions,
                "remediation_plan": remediation_plan,
                "executed_step_reruns": executed_step_reruns,
                "bundle_updated": bundle_updated,
                "upstream_rerun_failed": upstream_rerun_failed,
            }
        )
        if combined_passed:
            break
        if args.disable_auto_revise or upstream_rerun_failed:
            break

    out_cards = run_dir / "01_scene_skeleton_cards.md"
    out_chain = run_dir / "02_chain_check_report.md"
    out_check = run_dir / "03_self_check.json"
    out_trace = run_dir / "04_trace.json"
    out_retry = run_dir / "05_retry_report.json"
    out_pressure = run_dir / "06_pressure_test_report.md"
    out_pressure_check = run_dir / "07_pressure_self_check.json"
    out_remediation = run_dir / "08_remediation_plan.json"

    _write_text(out_cards, _render_scene_cards_md(artifacts.scene_skeleton_cards))
    _write_text(out_chain, _render_chain_report_md(artifacts.chain_check_report))
    _write_text(out_check, json.dumps(artifacts.self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_trace, json.dumps(_trace_payload(artifacts), ensure_ascii=False, indent=2))
    _write_text(out_retry, json.dumps(_retry_report_payload(attempt_records, max_retries), ensure_ascii=False, indent=2))
    _write_text(out_pressure, _render_pressure_test_report_md(artifacts.pressure_test_report))
    _write_text(out_pressure_check, json.dumps(artifacts.pressure_self_check.model_dump(mode="json"), ensure_ascii=False, indent=2))
    _write_text(out_remediation, json.dumps(_remediation_plan_payload(attempt_records), ensure_ascii=False, indent=2))

    print(f"tmp_id: {tmp_id}")
    _print_outputs([out_cards, out_chain, out_check, out_trace, out_retry, out_pressure, out_pressure_check, out_remediation])


if __name__ == "__main__":
    main()
