"""
Shared data models for the script-building pipeline.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class ReviewStatus(str, Enum):
    """Review status for reviewable artifacts."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class CharacterConcept(BaseModel):
    """A lightweight character concept used in Stage 1 output."""

    name: str = Field(..., description="角色名称")
    role: str = Field(..., description="角色定位：主角/反角/配角")
    brief_description: str = Field(..., description="简要描述")
    key_traits: List[str] = Field(default_factory=list, description="关键特质")


class ConceptualDesign(BaseModel):
    """Structured concept design (Stage 1 output)."""

    inspiration_source: str = Field(..., description="灵感来源（原始输入/概述）")
    inspiration_type: str = Field(..., description="灵感类型：个人经历/文学作品/真实事件/新闻/其他")

    core_theme: str = Field(..., description="核心主题")
    theme_statement: str = Field(..., description="主题句（一句话概括）")
    emotional_goal: str = Field(..., description="希望带给观众的情感与思考")

    initial_characters: List[CharacterConcept] = Field(default_factory=list, description="初步角色设定")

    genre: str = Field(..., description="类型：剧情/喜剧/惊悚/科幻/其他")
    tone: str = Field(..., description="基调/风格")
    narrative_style: str = Field(..., description="叙事方式")

    target_audience: str = Field(..., description="目标观众")

    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class Script(BaseModel):
    """Final script output (Stage 3)."""

    theme: str = Field(..., description="主题")
    content: str = Field(..., description="剧本文本")
    scenes: List[str] = Field(default_factory=list, description="解析得到的场景列表")
    review_status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="审核状态")
    review_feedback: Optional[str] = Field(default=None, description="审核反馈")


class InspirationAnalysis(BaseModel):
    """Stage 1 - Inspiration source analysis output."""

    seed_sources: List[str] = Field(default_factory=list, description="seed 检索命中的 KB 文档相对路径")
    retrieved_sources: List[str] = Field(
        default_factory=list,
        description="改写查询检索命中的 KB 文档相对路径（可能跨多个思想框架）",
    )

    inspiration_source: str = Field(..., description="用户灵感原始输入（或概述）")
    inspiration_type: str = Field(..., description="个人经历/文学作品/真实事件/新闻/其他")
    core_value: str = Field(..., description="灵感的核心价值（可用于驱动主题与冲突）")
    key_themes: List[str] = Field(default_factory=list, description="可检索/可创作的关键词")
    rewritten_queries: List[str] = Field(default_factory=list, description="用于知识库检索的改写查询")
    retrieved_context: str = Field(default="", description="检索到的参考上下文（已截断/合并）")


class PhilosophicalPropositionCard(BaseModel):
    """Deliverable 1: 1-page philosophical proposition card."""

    assertion: str = Field(..., description="主张（1句）")
    counter_assertion: str = Field(..., description="反主张（1句）")
    dilemma: str = Field(..., description="困境（1句）")
    dramatic_question: str = Field(..., description="戏剧问题（1句）")
    theme_keywords: List[str] = Field(..., description="主题关键词（5–10个）")


class ConflictRealitySliceRow(BaseModel):
    """One row in Deliverable 2 matrix."""

    value_conflict: str = Field(..., description="由命题拆分出的价值冲突（1句）")
    scenes_by_container: Dict[str, str] = Field(
        default_factory=dict,
        description="按现实容器分类的“现实切片（概念层）”（每格1句）",
    )


class ConflictRealitySliceMatrix(BaseModel):
    """Deliverable 2: 1-page conflict & reality slice matrix."""

    containers: List[str] = Field(..., description="现实容器列（如 家庭/医院/公司/司法/战争/学校/移民）")
    rows: List[ConflictRealitySliceRow] = Field(..., description="矩阵行（3–6条价值冲突）")


class VariabilityType(str, Enum):
    """Character variability class used in Step 2."""

    FIXED = "固定型"
    SWING = "摇摆型"
    COLLAPSE = "崩溃型"
    SUBVERSIVE = "颠覆型"


class CharacterSlot(BaseModel):
    """Step 2 slot translated from conflict matrix."""

    slot: str = Field(..., description="角色槽位/功能位置")
    stance: str = Field(..., description="立场句：为了X，必须牺牲Y")
    actionable_goal: str = Field(..., description="可拍的行动性目标")


class DependencyArrow(BaseModel):
    """Directed dependency edge between two character slots."""

    source_slot: str = Field(..., description="依赖发起方")
    target_slot: str = Field(..., description="依赖对象")
    dependency_type: str = Field(..., description="经济依赖/情感依赖/身份依赖/道德依赖")
    reason: str = Field(..., description="依赖原因")


class CharacterMatrixRole(BaseModel):
    """One row in the final Step 2 character matrix."""

    role_code: str = Field(..., description="角色代号，如 A/B/C")
    slot: str = Field(..., description="角色/槽位")
    stance: str = Field(..., description="立场一句话")
    actionable_goal: str = Field(..., description="具体目标（可拍）")
    desire: str = Field(..., description="深层欲望")
    fear: str = Field(..., description="深层恐惧")
    power_resources: List[str] = Field(default_factory=list, description="权力资源（牌）")
    dependency_targets: List[str] = Field(default_factory=list, description="依赖对象")
    antagonist: str = Field(..., description="对抗对象")
    ally: str = Field(..., description="同盟对象")
    alliance_trade: str = Field(..., description="同盟交换条件")
    hostage_tie: str = Field(..., description="绑架线（不能走的关系）")
    variability: VariabilityType = Field(..., description="可变性标签")
    trigger: str = Field(..., description="触发器（恐惧被触发）")
    escalation_action: str = Field(..., description="升级动作（极端行动）")


class CharacterChoiceScene(BaseModel):
    """Step 11 must-have scene for each role."""

    slot: str = Field(..., description="角色/槽位")
    scene: str = Field(..., description="选择场景句")


class Step2SelfCheck(BaseModel):
    """Step 12 quick validation result for matrix playability."""

    has_blocking_relations: bool = Field(..., description="是否存在目标互相阻碍")
    has_dependencies: bool = Field(..., description="是否存在有效依赖关系")
    has_power_resources: bool = Field(..., description="是否所有角色手中有牌")
    has_change_roles: bool = Field(..., description="是否至少有1个摇摆/颠覆角色")
    passed: bool = Field(..., description="是否通过四项自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class SceneAxisSourceType(str, Enum):
    """Source type for high-tension conflict axes."""

    DIRECT_GOAL = "直接目标冲突"
    VALUE_CONFLICT = "隐性价值冲突"
    DEPENDENCY_CROSS = "依赖与对抗交叉"
    SWING_TRIANGLE = "摇摆三角"


class SceneConflictAxis(BaseModel):
    """Step 3 core conflict axis."""

    axis_id: str = Field(..., description="冲突轴代号，如 AX1")
    force_a: str = Field(..., description="力量A")
    force_b: str = Field(..., description="力量B")
    axis_statement: str = Field(..., description="A 要 X，B 必须阻止")
    source_type: SceneAxisSourceType = Field(..., description="冲突源类型")
    burst_condition: str = Field(..., description="爆发条件：若不在此刻行动会失去什么")


class SceneMatrixRow(BaseModel):
    """One row in Step 3 scene matrix."""

    scene_id: str = Field(..., description="场次代号，如 S1")
    conflict_axis: str = Field(..., description="冲突轴（谁 vs 谁）")
    participants: List[str] = Field(default_factory=list, description="参与者")
    forced_chooser: str = Field(..., description="必须当场做出选择的人")
    time_pressure: str = Field(..., description="时间压力（为什么必须现在）")
    space: str = Field(..., description="场景空间")
    space_power_structure: str = Field(..., description="该空间的权力结构")
    scene_goal: str = Field(..., description="该场景必须决定的核心目标")
    surface_action: str = Field(..., description="表层行动（发生了什么）")
    deep_choice: str = Field(..., description="深层选择（真正选什么）")
    cost_a: str = Field(..., description="选择A的代价")
    cost_b: str = Field(..., description="选择B的代价")
    reversal_point: str = Field(..., description="逆转点")
    info_rearrangement: str = Field(..., description="信息重排（观众获得的新结构信息）")
    power_shift: str = Field(..., description="权力变化（场景后矩阵变化）")
    escalation_level: int = Field(..., ge=1, le=5, description="升级等级（1-5）")


class Step3SelfCheck(BaseModel):
    """Step 3 scene-matrix validation result."""

    has_time_pressure: bool = Field(..., description="是否存在明确时间压力")
    has_forced_choice: bool = Field(..., description="是否存在不可两全选择")
    has_power_shift: bool = Field(..., description="是否存在场后权力变化")
    has_info_rearrangement: bool = Field(..., description="是否存在新信息重排")
    has_level_progression: bool = Field(..., description="升级等级是否整体递增")
    passed: bool = Field(..., description="是否通过场景矩阵自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class CausalType(str, Enum):
    """Causal connection type used in Step 4."""

    DECISION = "决策因果"
    RESOURCE = "资源因果"
    INFORMATION = "信息因果"
    RELATION = "关系因果"
    INSTITUTIONAL = "制度因果"
    PHYSIOLOGICAL = "生理现实因果"


class CausalTypeDefinition(BaseModel):
    """One causal type definition row."""

    causal_type: CausalType = Field(..., description="因果类型")
    definition: str = Field(..., description="类型定义")
    usage_rule: str = Field(..., description="连接使用规则")


class SceneCausalCard(BaseModel):
    """Step 4 scene causal card (10 fields)."""

    scene_id: str = Field(..., description="场景编号")
    participants: List[str] = Field(default_factory=list, description="参与者")
    goal: str = Field(..., description="目标（本场必须决定什么）")
    resistance: str = Field(..., description="阻力（谁/什么阻止）")
    choice: str = Field(..., description="选择（A或B）")
    action: str = Field(..., description="行动（可拍动作）")
    result: str = Field(..., description="结果（发生了什么变化）")
    cost: str = Field(..., description="代价（失去什么/欠下什么）")
    new_information: str = Field(..., description="新信息")
    matrix_change: str = Field(..., description="矩阵变化（权力/依赖/立场）")


class SceneConsequenceHook(BaseModel):
    """Step 4 consequence hooks + unresolved need per scene."""

    scene_id: str = Field(..., description="场景编号")
    world_state_hook: str = Field(..., description="结果钩子（世界状态变化）")
    debt_hook: str = Field(..., description="债务钩子")
    trigger_hook: str = Field(..., description="触发钩子")
    unresolved_need: str = Field(..., description="未解决需求")


class CausalEdge(BaseModel):
    """Candidate causal edge between two scenes."""

    edge_id: str = Field(..., description="因果边编号")
    from_scene: str = Field(..., description="起始场景")
    to_scene: str = Field(..., description="目标场景")
    causal_types: List[CausalType] = Field(default_factory=list, description="使用的因果类型（可复合）")
    hook_used: str = Field(..., description="触发该边的上游钩子")
    target_need: str = Field(..., description="下游场景要处理的需求")
    external_so_what: str = Field(..., description="外部所以")
    character_so_what: str = Field(..., description="人物所以")
    temporal_so_what: str = Field(..., description="时间所以")
    strength_score: int = Field(..., ge=0, le=3, description="连接强度分（0-3）")
    delete_test_pass: bool = Field(..., description="删除检验是否通过")
    replace_test_pass: bool = Field(..., description="替换检验是否通过")
    delay_test_pass: bool = Field(..., description="拖延检验是否通过")
    no_action_test_pass: bool = Field(..., description="无行动检验是否通过")
    matrix_test_pass: bool = Field(..., description="矩阵检验是否通过")
    failed_checks: List[str] = Field(default_factory=list, description="未通过项")
    repair_action: str = Field(..., description="修复动作")


class SublineReflow(BaseModel):
    """Subline to mainline backflow specification."""

    sub_scene: str = Field(..., description="副线场景")
    enter_main_scene: str = Field(..., description="进入主线的接口点")
    backflow_main_scene: str = Field(..., description="反噬主线的接口点")
    backflow_statement: str = Field(..., description="副线回流句")


class CausalChainNodeTable(BaseModel):
    """Important nodes on main causal chain."""

    ignition_point: str = Field(..., description="起爆点")
    first_major_cost: str = Field(..., description="第一次重大代价点")
    irreversible_mechanism: str = Field(..., description="中段不可逆机制点")
    collapse_point: str = Field(..., description="崩塌点")
    final_choice: str = Field(..., description="终局选择点")


class Step4SelfCheck(BaseModel):
    """Step 4 causal-chain validation result."""

    has_complete_cards: bool = Field(..., description="场景因果卡是否字段完整")
    has_hooks_and_needs: bool = Field(..., description="是否形成后果钩子与需求池")
    has_hard_main_chain: bool = Field(..., description="主链是否以强因果连接为主")
    has_subline_backflow: bool = Field(..., description="是否形成副线回流")
    has_weak_edge_fixes: bool = Field(..., description="弱连接是否给出修复动作")
    passed: bool = Field(..., description="是否通过 Step4 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class SceneIntensityScore(BaseModel):
    """Step 5 intensity scoring row for one scene."""

    scene_id: str = Field(..., description="场景编号")
    risk_level: int = Field(..., ge=1, le=5, description="风险等级（Loss Scale）")
    irreversibility: int = Field(..., ge=1, le=5, description="不可逆程度")
    time_pressure: int = Field(..., ge=1, le=5, description="时间压力")
    impact_scope: int = Field(..., ge=1, le=5, description="波及范围")
    raw_score: int = Field(..., description="原始强度分（四项相加）")
    combined_score: int = Field(..., description="综合强度分（用于曲线）")
    delta_from_previous: int = Field(..., description="与前一场差值")
    amplifiers_applied: List[str] = Field(default_factory=list, description="本场应用的强度放大器")
    rationale: str = Field(..., description="评分依据简述")


class RetreatContractionEntry(BaseModel):
    """Step 5 retreat-shrink map row."""

    scene_id: str = Field(..., description="场景编号")
    closed_routes: List[str] = Field(default_factory=list, description="本场关闭的退路")
    lost_resources: List[str] = Field(default_factory=list, description="本场损失的资源")
    new_constraints: List[str] = Field(default_factory=list, description="本场新增结构约束")
    remaining_routes: List[str] = Field(default_factory=list, description="场后剩余退路")
    remaining_route_count: int = Field(..., ge=0, description="场后剩余退路数量")


class IrreversibleNodeEntry(BaseModel):
    """Step 5 key irreversible node."""

    node_type: str = Field(..., description="节点类型（第一次重大代价/中段不可逆等）")
    scene_id: str = Field(..., description="对应场景编号")
    why_irreversible: str = Field(..., description="不可逆原因")
    impact_scope_note: str = Field(..., description="影响范围说明")
    matrix_change_note: str = Field(..., description="人物矩阵变化说明")


class PressureRhythmPlan(BaseModel):
    """Step 5 rhythm plan with fake/true climax and buffers."""

    phase_one_scenes: List[str] = Field(default_factory=list, description="第一阶段场景（风险显性化）")
    phase_two_scenes: List[str] = Field(default_factory=list, description="第二阶段场景（退路收缩）")
    phase_three_scenes: List[str] = Field(default_factory=list, description="第三阶段场景（不可逆）")
    fake_climax_scene: str = Field(..., description="假高潮场景")
    true_climax_scene: str = Field(..., description="真高潮场景")
    buffer_scenes: List[str] = Field(default_factory=list, description="缓冲场景")
    explanation: str = Field(..., description="压力节奏说明")


class AmplifierUsageEntry(BaseModel):
    """Step 5 amplifier usage record row."""

    scene_id: str = Field(..., description="场景编号")
    amplifiers: List[str] = Field(default_factory=list, description="使用的强度放大器")
    evidence: str = Field(..., description="使用依据")


class EmotionTemperatureEntry(BaseModel):
    """Step 5 emotional temperature map row."""

    scene_id: str = Field(..., description="场景编号")
    temperature: int = Field(..., ge=1, le=5, description="情绪温度")
    state: str = Field(..., description="温度状态")
    function: str = Field(..., description="节奏功能（升压/缓冲/高潮）")
    reason: str = Field(..., description="判定依据")


class Step5SelfCheck(BaseModel):
    """Step 5 pressure blueprint validation result."""

    has_intensity_table: bool = Field(..., description="是否形成完整强度评分表")
    has_curve_progression: bool = Field(..., description="强度曲线是否形成前缓后陡的整体递进")
    has_retreat_contraction: bool = Field(..., description="是否形成退路持续收缩")
    has_irreversible_nodes: bool = Field(..., description="关键不可逆节点是否齐备")
    has_climax_design: bool = Field(..., description="是否形成假高潮+真高潮+缓冲设计")
    has_advanced_outputs: bool = Field(..., description="是否产出进阶图谱（放大器/情绪温度）")
    passed: bool = Field(..., description="是否通过 Step5 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class CognitiveObjectType(str, Enum):
    """Step 6 cognitive object type."""

    FACT = "事实"
    MOTIVE = "动机"
    RULE = "规则"
    RELATION = "关系"


class AudienceFunctionTag(str, Enum):
    """Step 6 audience-function tag."""

    SUSPENSE = "悬念"
    MYSTERY = "谜团"
    COMPLICITY = "同谋感"
    REVERSAL = "反转"
    CONFIRMATION = "确认"
    MISDIRECT = "误导"
    ESCALATION = "升维"


class AudienceKnowledgeMode(str, Enum):
    """Step 6 audience knowledge mode."""

    OMNISCIENT = "全知"
    PARTIAL = "半知"
    MISINFORMED = "错知"
    FORESHADOW = "先知"
    DELAYED = "后知"
    SPLIT = "分裂知情"


class CognitiveObjectEntry(BaseModel):
    """Step 6 cognitive object list row."""

    object_type: CognitiveObjectType = Field(..., description="认知对象类型")
    description: str = Field(..., description="该对象在本故事中的具体内容")


class InformationKIP(BaseModel):
    """Step 6 key information point (KIP)."""

    kip_id: str = Field(..., description="KIP 编号，如 K1")
    cognition_shift: str = Field(..., description="观众认知变化描述（从误解/未知到理解/确信）")
    cognitive_object: CognitiveObjectType = Field(..., description="认知对象类型")
    function_tag: AudienceFunctionTag = Field(..., description="观众功能标签")
    audience_question: str = Field(..., description="该 KIP 触发的观众问题")


class KIPQuestionMapRow(BaseModel):
    """Step 6 KIP to audience-question row."""

    kip_id: str = Field(..., description="KIP 编号")
    audience_question: str = Field(..., description="该 KIP 对应的观众问题")
    expected_direction: str = Field(..., description="该问题引导的期待方向")


class InformationReleaseRow(BaseModel):
    """Step 6 final information-release table row."""

    kip_id: str = Field(..., description="KIP 编号")
    cognitive_object: CognitiveObjectType = Field(..., description="认知对象")
    function_tag: AudienceFunctionTag = Field(..., description="观众功能标签")
    audience_question: str = Field(..., description="观众问题")
    knowledge_mode: AudienceKnowledgeMode = Field(..., description="观众知情模式")
    audience_cognitive_state: str = Field(..., description="认知状态（观众当前以为发生了什么）")
    expectation_direction: str = Field(..., description="期待方向（观众等着验证什么）")
    emotional_tension: str = Field(..., description="情绪张力（紧张/好奇/恐惧/心疼等）")
    judgment_stance: str = Field(..., description="判断立场（站谁/恨谁/信谁）")
    blocking_mechanism: str = Field(..., description="封锁机制（为何不能更早释放）")
    release_carrier: str = Field(..., description="释放载体（行动证据/代价落地/第三方宣判等）")
    intensity_position: str = Field(..., description="放置位置（强度区间）")
    placement_purpose: str = Field(..., description="放置目的（寒意/爆炸/重估）")
    mislead_basis: str = Field(..., description="误导依据")
    overturn_basis: str = Field(..., description="推翻依据")
    post_release_change: str = Field(..., description="释放后对选择空间/风险/关系/权力的改变")


class MisleadOverturnRow(BaseModel):
    """Step 6 mislead-overturn mapping row."""

    kip_id: str = Field(..., description="KIP 编号")
    mislead_basis: str = Field(..., description="误导依据")
    overturn_basis: str = Field(..., description="推翻依据")


class Step6SelfCheck(BaseModel):
    """Step 6 information-release validation result."""

    has_continuous_question_chain: bool = Field(..., description="观众问题链是否连续")
    has_non_exposition_carriers: bool = Field(..., description="是否避免连续口述说明主导")
    has_structural_change_after_release: bool = Field(..., description="信息释放后是否改变结构选择空间")
    passed: bool = Field(..., description="是否通过 Step6 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class AudienceEmotionDirection(str, Enum):
    """Step 7 audience emotion direction."""

    FEAR = "恐惧"
    ANGER = "愤怒"
    SADNESS = "悲伤"
    ABSURD = "荒诞"
    HOPE = "希望"
    SHAME = "羞耻"
    LOVE = "爱"


class SceneEmotionTemperatureRow(BaseModel):
    """Step 7 emotion temperature row per scene."""

    scene_id: str = Field(..., description="场景编号")
    intensity_level: int = Field(..., ge=1, le=5, description="对应强度等级")
    emotion_temperature: int = Field(..., ge=1, le=5, description="情绪温度值")
    emotion_direction: AudienceEmotionDirection = Field(..., description="情绪方向")
    emotion_target: str = Field(..., description="情绪指向对象")
    has_reversal: bool = Field(..., description="是否发生情绪逆转")
    is_buffer: bool = Field(..., description="是否为缓冲场景")
    release_degree: int = Field(..., ge=0, le=5, description="释放程度（0-5）")
    audience_expectation_question: str = Field(..., description="观众期待问题")
    has_emotion_misalignment: bool = Field(..., description="是否制造观众-角色情绪错位")
    rationale: str = Field(..., description="判定依据")


class EmotionTemperatureCurvePlan(BaseModel):
    """Step 7 emotion breathing and curve design."""

    opening_emotion: str = Field(..., description="开场主导情绪")
    ending_emotion: str = Field(..., description="结尾主导情绪")
    echo_note: str = Field(..., description="开结尾呼应说明")
    reversal_points: List[str] = Field(default_factory=list, description="情绪逆转点场景")
    empathy_peak_scene: str = Field(..., description="共情峰值场景")
    cold_burst_scenes: List[str] = Field(default_factory=list, description="冷爆点场景")
    numb_segment_notes: List[str] = Field(default_factory=list, description="潜在麻木段说明")
    rhythm_explanation: str = Field(..., description="情绪呼吸结构说明")


class Step7SelfCheck(BaseModel):
    """Step 7 emotion-temperature validation result."""

    has_emotion_diversity: bool = Field(..., description="情绪类型是否足够多样")
    avoids_emotion_numb_segment: bool = Field(..., description="是否避免连续高温麻木段")
    has_empathy_peak: bool = Field(..., description="是否存在共情峰值")
    has_two_reversals: bool = Field(..., description="是否至少两次情绪逆转")
    has_opening_ending_echo: bool = Field(..., description="结尾情绪是否与开头形成呼应")
    passed: bool = Field(..., description="是否通过 Step7 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class SceneOverviewMatrixRow(BaseModel):
    """Step 8 scene overview matrix row."""

    scene_id: str = Field(..., description="场景编号")
    intensity_level: int = Field(..., ge=1, le=5, description="强度等级")
    retreat_change: str = Field(..., description="退路变化")
    is_irreversible: bool = Field(..., description="是否不可逆")
    information_function_kip: str = Field(..., description="信息功能（KIP）")
    emotion_temperature: int = Field(..., ge=1, le=5, description="情绪温度")
    emotion_direction: AudienceEmotionDirection = Field(..., description="情绪方向")
    theme_function: str = Field(..., description="主题功能（价值冲突点）")
    is_climax_node: bool = Field(..., description="是否高潮节点")


class PeakAlignmentReport(BaseModel):
    """Step 8 peak alignment calibration report."""

    intensity_peak_scene: str = Field(..., description="强度最高点")
    emotion_peak_scene: str = Field(..., description="情绪最高点")
    information_reveal_peak_scene: str = Field(..., description="信息最大揭露点")
    theme_awakening_scene: str = Field(..., description="主题觉醒点")
    has_fake_peak: bool = Field(..., description="是否存在假峰值")
    is_peak_too_early: bool = Field(..., description="峰值是否过早")
    alignment_summary: str = Field(..., description="峰值对齐结论")
    calibration_actions: List[str] = Field(default_factory=list, description="校准动作")


class HighPressureLoadFixEntry(BaseModel):
    """Step 8 high-pressure cognitive-load correction entry."""

    scene_id: str = Field(..., description="场景编号")
    overload_signals: List[str] = Field(default_factory=list, description="高压认知负载信号")
    load_issue: str = Field(..., description="负载问题描述")
    fix_action: str = Field(..., description="修正动作")


class RetreatEmotionSyncEntry(BaseModel):
    """Step 8 retreat-emotion sync calibration entry."""

    scene_id: str = Field(..., description="场景编号")
    retreat_change: str = Field(..., description="退路变化")
    emotion_response: str = Field(..., description="观众情绪响应")
    is_synced: bool = Field(..., description="是否同步")
    sync_fix_action: str = Field(..., description="不同步时修复动作")


class InfoMisalignmentDesignEntry(BaseModel):
    """Step 8 info-emotion misalignment design entry."""

    scene_id: str = Field(..., description="场景编号")
    misalignment_type: str = Field(..., description="错位类型")
    design_statement: str = Field(..., description="错位设计说明")
    expected_effect: str = Field(..., description="预期效果")


class ThemeCouplingNote(BaseModel):
    """Step 8 theme coupling note per scene."""

    scene_id: str = Field(..., description="场景编号")
    theme_conflict_point: str = Field(..., description="主题冲突点")
    expression_mode: str = Field(..., description="表达方式（行动/沉默/代价）")
    coupling_note: str = Field(..., description="主题与结构耦合说明")


class ClimaxStructureConfirmation(BaseModel):
    """Step 8 climax structure confirmation."""

    false_climax_scene: str = Field(..., description="假高潮场景")
    true_climax_scene: str = Field(..., description="真高潮场景")
    has_false_solution: bool = Field(..., description="是否存在假解决")
    closure_rewrite_opening: str = Field(..., description="结尾如何重写开头")
    confirmed: bool = Field(..., description="高潮结构是否确认通过")
    confirmation_note: str = Field(..., description="确认说明")


class Step8SelfCheck(BaseModel):
    """Step 8 coupling-calibration validation result."""

    has_overview_matrix: bool = Field(..., description="是否形成场景总览矩阵")
    has_peak_alignment: bool = Field(..., description="是否形成峰值对齐报告")
    has_high_pressure_fixes: bool = Field(..., description="是否形成高压负载修正记录")
    has_retreat_emotion_sync: bool = Field(..., description="是否形成退路-情绪同步记录")
    has_info_misalignment_design: bool = Field(..., description="是否形成信息错位设计")
    has_theme_coupling: bool = Field(..., description="是否形成主题耦合说明")
    has_climax_confirmation: bool = Field(..., description="是否形成高潮结构确认书")
    passed: bool = Field(..., description="是否通过 Step8 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class ExpressionLeadType(str, Enum):
    """Step 9 primary audience-driving curve type."""

    INTENSITY = "强度驱动"
    INFORMATION = "信息驱动"
    EMOTION = "情绪驱动"
    THEME = "主题驱动"


class GlobalExpressionRules(BaseModel):
    """Step 9 global expression framework."""

    lead_type: ExpressionLeadType = Field(..., description="主导曲线类型")
    lead_statement: str = Field(..., description="主导体验一句话")
    expression_priority_stack: List[str] = Field(default_factory=list, description="表达优先级栈")
    priority_enforcement_rule: str = Field(..., description="优先级执行总规则")
    information_carrier_strategy: str = Field(..., description="信息载体策略（行动证据/代价落地/口述解释）")
    emotion_syntax_rules: List[str] = Field(default_factory=list, description="情绪语法规则（建议3条）")
    theme_presentation_strategy: str = Field(..., description="主题呈现策略（反说教）")
    direct_proposition_allowance: str = Field(..., description="允许直接命题对白的边界")


class SegmentExpressionStrategyRow(BaseModel):
    """Step 9 segment-level expression strategy row."""

    segment_id: str = Field(..., description="段落编号，如 SEG1")
    segment_name: str = Field(..., description="段落名称（启动段/收缩段/崩塌段/余震段等）")
    scene_ids: List[str] = Field(default_factory=list, description="该段包含的场景编号")
    audience_task: str = Field(..., description="该段观众主要追踪任务")
    expectation_question: str = Field(..., description="该段观众期待问题")
    expression_mix: str = Field(..., description="段落表达配比倾向")
    emotional_mode: str = Field(..., description="段落情绪表达方式")
    pacing_mode: str = Field(..., description="段落节奏方式（快切/慢燃等）")
    taboo_list: List[str] = Field(default_factory=list, description="段落禁忌清单")
    signature_actions_or_motifs: List[str] = Field(default_factory=list, description="段落标志性动作/空间母题")


class SceneExpressionSheetRow(BaseModel):
    """Step 9 per-scene expression sheet row."""

    scene_id: str = Field(..., description="场景编号")
    audience_experience_goal: str = Field(..., description="本场观众体验主目标")
    leave_feeling: str = Field(..., description="离场感受")
    next_expectation: str = Field(..., description="离场后期待")
    kip_reference: str = Field(..., description="对应 KIP 或信息功能点")
    information_carrier: str = Field(..., description="信息呈现方式")
    credibility_basis: str = Field(..., description="观众相信该信息的证据基础")
    emotion_execution_methods: List[str] = Field(default_factory=list, description="情绪温度执行手段（2-3个）")
    power_visibility_grammar: str = Field(..., description="权力可见化语法")
    action_probe: str = Field(..., description="行动骨架-试探动作")
    action_escalation: str = Field(..., description="行动骨架-越界动作")
    action_point_of_no_return: str = Field(..., description="行动骨架-不可回头动作/撤退代价")
    dialogue_rule: str = Field(..., description="对白规则（施压/交换/伪装）")
    silence_point: str = Field(..., description="留白点")
    scene_end_hook: str = Field(..., description="场景结束钩子")


class ExpressionConsistencyReport(BaseModel):
    """Step 9 full-story expression consistency check report."""

    carrier_consistency_note: str = Field(..., description="载体一致性检查结论")
    emotion_rhythm_note: str = Field(..., description="情绪节奏检查结论")
    theme_subtlety_note: str = Field(..., description="主题隐蔽性检查结论")
    key_risks: List[str] = Field(default_factory=list, description="发现的主要风险")
    fix_actions: List[str] = Field(default_factory=list, description="修正动作建议")


class Step9SelfCheck(BaseModel):
    """Step 9 expression-system validation result."""

    has_global_rules: bool = Field(..., description="是否形成全局表达规则")
    has_segment_strategies: bool = Field(..., description="是否形成分段表达策略")
    has_scene_expression_sheets: bool = Field(..., description="是否形成逐场表达说明书")
    has_consistency_report: bool = Field(..., description="是否形成表达一致性自检报告")
    passed: bool = Field(..., description="是否通过 Step9 自检")
    notes: List[str] = Field(default_factory=list, description="自检说明")
    retry_suggestions: List[str] = Field(default_factory=list, description="未通过时的修改建议")


class BlankFunctionType(str, Enum):
    """Step 10 blank-point function type."""

    PRESSURE = "增压"
    SUSPENSE = "增疑"
    PAIN = "增痛"
    ABSURD = "增荒诞"


class SceneSkeletonCard(BaseModel):
    """Step 10 per-scene skeleton card."""

    scene_id: str = Field(..., description="Scene id, e.g. S1")
    scene_title: str = Field(..., description="Scene title in verb phrase style")

    chain_position: str = Field(..., description="Position in causal chain")
    previous_consequence: str = Field(..., description="Incoming pressure from previous scene")
    required_need: str = Field(..., description="Need that must be handled in this scene")

    intensity_level: int = Field(..., ge=1, le=5, description="Intensity level")
    emotion_temperature: int = Field(..., ge=1, le=5, description="Emotion temperature")
    emotion_direction: AudienceEmotionDirection = Field(..., description="Audience emotion direction")
    emotion_target: str = Field(..., description="Audience emotion target")

    kip_reference: str = Field(..., description="KIP reference")
    information_carrier: str = Field(..., description="Information carrier type")
    theme_function: str = Field(..., description="Theme function for this scene")
    expression_priority: str = Field(..., description="Expression priority in this scene")

    audience_task: str = Field(..., description="Audience task for this scene")
    structure_task: str = Field(..., description="Structural task for this scene")
    entry_state: str = Field(..., description="Entry state with pressure/resources/emotion")
    space_power: str = Field(..., description="Space and power structure")

    a_goal_irreplaceability: str = Field(..., description="A goal and why it must happen now")
    b_goal: str = Field(..., description="B positive goal")
    trigger: str = Field(..., description="Trigger that ignites confrontation")

    action_probe: str = Field(..., description="Probe action")
    action_escalation: str = Field(..., description="Escalation action")
    action_no_return_or_retreat: str = Field(..., description="Point-of-no-return or retreat action")

    key_choice: str = Field(..., description="Hard choice summary")
    option_a: str = Field(..., description="Option A")
    option_b: str = Field(..., description="Option B")
    cost_a: str = Field(..., description="Cost of option A")
    cost_b: str = Field(..., description="Cost of option B")

    information_presentation: str = Field(..., description="How information is presented and re-judged")
    result: str = Field(..., description="Result of this scene")
    cost: str = Field(..., description="Cost generated by this scene")
    ending_hook: str = Field(..., description="Ending hook")
    next_scene_mandatory_need: str = Field(..., description="Mandatory need for next scene")
    intensity_up: bool = Field(..., description="Whether intensity rises after this scene")
    retreat_down: bool = Field(..., description="Whether retreat space shrinks after this scene")

    blank_point: str = Field(..., description="Blank point / silence point")
    blank_function: BlankFunctionType = Field(..., description="Blank-point function")

    marker_info: str = Field(..., description="Info marker")
    marker_emotion: str = Field(..., description="Emotion marker")
    marker_theme: str = Field(..., description="Theme marker")


class SceneSkeletonChainReport(BaseModel):
    """Step 10 full-story skeleton linkage report."""

    causal_hook_check: str = Field(..., description="A. Causal hook continuity check")
    intensity_retreat_check: str = Field(..., description="B. Intensity and retreat sync check")
    information_load_check: str = Field(..., description="C. Information load check")
    emotion_rhythm_check: str = Field(..., description="D. Emotion rhythm check")
    key_risks: List[str] = Field(default_factory=list, description="Key risks")
    fix_actions: List[str] = Field(default_factory=list, description="Fix actions")


class Step10SelfCheck(BaseModel):
    """Step 10 scene-writing validation result."""

    has_scene_cards: bool = Field(..., description="Whether scene cards are generated")
    has_input_headers: bool = Field(..., description="Whether fixed input header is present")
    has_three_step_actions: bool = Field(..., description="Whether 3-step actions are present")
    has_hard_choices: bool = Field(..., description="Whether hard choices are present")
    has_chain_report: bool = Field(..., description="Whether chain report is present")
    passed: bool = Field(..., description="Whether Step10 passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")


class PressureTestIntensityRow(BaseModel):
    """Step 10 pressure-test intensity re-check row."""

    scene_id: str = Field(..., description="Scene id")
    intensity_level: int = Field(..., ge=1, le=5, description="Re-scored intensity level")
    irreversibility_level: int = Field(..., ge=1, le=5, description="Re-scored irreversibility")
    retreat_reduced: bool = Field(..., description="Whether retreat options are reduced")
    curve_risk_note: str = Field(..., description="Intensity-curve risk note for this scene")


class PressureTestEmotionRow(BaseModel):
    """Step 10 pressure-test emotion re-check row."""

    scene_id: str = Field(..., description="Scene id")
    emotion_temperature: int = Field(..., ge=1, le=5, description="Re-scored emotion temperature")
    emotion_direction: AudienceEmotionDirection = Field(..., description="Emotion direction")
    dialogue_dilution_risk: bool = Field(..., description="Whether dialogue dilutes emotion")
    numbness_risk: bool = Field(..., description="Whether this scene contributes to emotional numbness")
    empathy_hold_strength: int = Field(..., ge=1, le=5, description="Whether empathy peak can hold")
    note: str = Field(..., description="Emotion re-check note")


class PressureTestInformationRow(BaseModel):
    """Step 10 pressure-test information re-check row."""

    scene_id: str = Field(..., description="Scene id")
    has_expository_block: bool = Field(..., description="Whether explanatory block exists")
    high_pressure_overload: bool = Field(..., description="Whether high-pressure scene carries too much information")
    duplicate_reveal: bool = Field(..., description="Whether repeated reveal exists")
    note: str = Field(..., description="Information re-check note")


class PressureTestThemeRow(BaseModel):
    """Step 10 pressure-test theme re-check row."""

    scene_id: str = Field(..., description="Scene id")
    action_expressed_theme: bool = Field(..., description="Whether theme is shown through action")
    preachy_dialogue_risk: bool = Field(..., description="Whether preachy dialogue appears")
    note: str = Field(..., description="Theme re-check note")


class Step10PressureTestReport(BaseModel):
    """Step 10 full pressure-test report."""

    intensity_rows: List[PressureTestIntensityRow] = Field(default_factory=list, description="Intensity re-check rows")
    emotion_rows: List[PressureTestEmotionRow] = Field(default_factory=list, description="Emotion re-check rows")
    information_rows: List[PressureTestInformationRow] = Field(default_factory=list, description="Information re-check rows")
    theme_rows: List[PressureTestThemeRow] = Field(default_factory=list, description="Theme re-check rows")

    has_mid_section_collapse: bool = Field(..., description="Whether middle section collapses")
    has_early_climax: bool = Field(..., description="Whether climax appears too early")
    has_post_climax_no_aftershock: bool = Field(..., description="Whether there is no aftershock after climax")

    has_dialogue_dilution: bool = Field(..., description="Whether dialogue dilution exists")
    has_continuous_high_temp_numbness: bool = Field(..., description="Whether continuous high-temperature numbness exists")
    empathy_peak_scene: str = Field(..., description="Empathy peak scene id")
    empathy_peak_holdable: bool = Field(..., description="Whether empathy peak can hold")

    has_expository_segments: bool = Field(..., description="Whether explanatory segments exist")
    has_high_pressure_info_overload: bool = Field(..., description="Whether high-pressure information overload exists")
    has_duplicate_revelations: bool = Field(..., description="Whether duplicate reveal exists")

    theme_action_expression_ok: bool = Field(..., description="Whether theme is mainly action-expressed")
    has_preachy_dialogue: bool = Field(..., description="Whether preachy dialogue exists")
    ending_rewrites_opening: bool = Field(..., description="Whether ending rewrites opening")

    overall_deformation_risk: str = Field(..., description="Overall structure-deformation risk summary")
    mandatory_fix_actions: List[str] = Field(default_factory=list, description="Mandatory fixes before next stage")


class Step10PressureSelfCheck(BaseModel):
    """Step 10 pressure-test self-check result."""

    has_intensity_retest: bool = Field(..., description="Whether intensity retest is present")
    has_emotion_retest: bool = Field(..., description="Whether emotion retest is present")
    has_information_retest: bool = Field(..., description="Whether information retest is present")
    has_theme_retest: bool = Field(..., description="Whether theme retest is present")
    passed: bool = Field(..., description="Whether pressure test passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")


class CharacterProfileMode(str, Enum):
    """Profile template family used by Step11 character generation."""

    HUMAN_12 = "human_12"
    UNIVERSAL_14 = "universal_14"


class CharacterSpecModule(BaseModel):
    """One executable module block in Step11 character spec."""

    module_code: str = Field(..., description="Module code, e.g. 01_identity_core")
    module_title: str = Field(..., description="Module title")
    objective: str = Field(..., description="Module objective")
    executable_details: List[str] = Field(default_factory=list, description="Executable details for production")
    observable_visual: List[str] = Field(default_factory=list, description="What audience can see")
    observable_audio: List[str] = Field(default_factory=list, description="What audience can hear")
    observable_interaction: List[str] = Field(default_factory=list, description="How this module affects interactions")
    continuity_rules: List[str] = Field(default_factory=list, description="Continuity rules across scenes")
    source_refs: List[str] = Field(default_factory=list, description="Anchors to prior-step artifacts")


class CharacterGenerationSpec(BaseModel):
    """One role/entity spec generated by Step11."""

    character_id: str = Field(..., description="Stable role id, e.g. C01")
    entity_name: str = Field(..., description="Role/entity name")
    entity_type: str = Field(..., description="Entity type: human/ai/system/...")
    profile_mode: CharacterProfileMode = Field(..., description="Spec template mode")
    identity_summary: str = Field(..., description="One-paragraph identity summary")
    anchor_from_steps: List[str] = Field(default_factory=list, description="Cross-step anchors")
    modules: List[CharacterSpecModule] = Field(default_factory=list, description="Module list")
    production_handoff: List[str] = Field(default_factory=list, description="Department-level handoff notes")
    risk_notes: List[str] = Field(default_factory=list, description="Execution risks")


class Step11SelfCheck(BaseModel):
    """Step 11 character-generation validation result."""

    has_character_specs: bool = Field(..., description="Whether character specs are generated")
    has_required_modules: bool = Field(..., description="Whether each spec has required module set")
    has_observable_layers: bool = Field(..., description="Whether presentable layer is complete")
    has_step_trace_anchoring: bool = Field(..., description="Whether specs anchor to prior-step outputs")
    has_executable_details: bool = Field(..., description="Whether modules include executable details")
    passed: bool = Field(..., description="Whether Step11 passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")


class Step12SceneSkeletonCard(BaseModel):
    """Step 12 multi-scene skeleton card with strict source anchoring."""

    scene_id: str = Field(..., description="Scene id, e.g. S1")
    scene_title: str = Field(..., description="Verb-phrase scene title")
    participants: List[str] = Field(default_factory=list, description="Participants in this scene")

    entry_point: str = Field(..., description="Who enters with what pressure state")
    target_and_resistance: str = Field(..., description="Immediate target and blocking force")

    action_probe: str = Field(..., description="Step 1 action: probe")
    action_escalation: str = Field(..., description="Step 2 action: escalation")
    action_commit_or_retreat: str = Field(..., description="Step 3 action: commit or retreat")

    key_choice: str = Field(..., description="Hard A/B choice summary")
    option_a: str = Field(..., description="Option A")
    option_b: str = Field(..., description="Option B")
    cost_a: str = Field(..., description="Cost of option A")
    cost_b: str = Field(..., description="Cost of option B")

    result: str = Field(..., description="Scene result")
    cost: str = Field(..., description="Scene cost or debt")
    hook: str = Field(..., description="Hook pushing next scene")

    kip_marker: str = Field(..., description="Information marker for this scene")
    emotion_marker: str = Field(..., description="Audience-emotion marker for this scene")
    theme_marker: str = Field(..., description="Theme-function marker for this scene")

    source_refs: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="Per-field source refs in `stepX.path` format",
    )


class Step12SelfCheck(BaseModel):
    """Step 12 scene-skeleton strict-anchor validation result."""

    has_multi_scene_coverage: bool = Field(..., description="Whether all required scenes are covered")
    has_required_card_fields: bool = Field(..., description="Whether cards contain required fields")
    has_three_step_actions: bool = Field(..., description="Whether each card has 3-step actions")
    has_hard_choices: bool = Field(..., description="Whether each card has hard A/B choice with costs")
    has_result_cost_hook: bool = Field(..., description="Whether each card includes result/cost/hook")
    has_source_refs_per_key_field: bool = Field(..., description="Whether key fields have source refs")
    has_cross_step_anchoring: bool = Field(..., description="Whether refs anchor to Step1-Step11 outputs")
    passed: bool = Field(..., description="Whether Step12 passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")


class SceneColorSystem(BaseModel):
    """Step 13 color system for one scene."""

    base: str = Field(..., description="Base color signature")
    accent: str = Field(..., description="Accent color signature")
    contamination: str = Field(..., description="Contamination/interference color")
    dry_wet_shift: str = Field(..., description="Dry/wet appearance shift")


class SceneSeasonalState(BaseModel):
    """Step 13 seasonal state profile."""

    phase: str = Field(..., description="Season phase")
    visible_evidence: List[str] = Field(default_factory=list, description="Visible seasonal evidence")


class SceneSensoryLayer(BaseModel):
    """Step 13 multi-sensory layer."""

    visual: str = Field(..., description="Visual sensory signal")
    audio: str = Field(..., description="Audio sensory signal")
    tactile: str = Field(..., description="Tactile/bodyfeel signal")
    odor: str = Field(..., description="Odor signal")


class SceneBuildRecipe(BaseModel):
    """Step 13 build recipe for production construction."""

    practical_set_ratio: str = Field(..., description="Practical set ratio")
    location_dress_ratio: str = Field(..., description="Location dressing ratio")
    digital_extension_ratio: str = Field(..., description="Digital extension ratio")
    materials_and_process: List[str] = Field(default_factory=list, description="Material/process details")


class SceneObservableItem(BaseModel):
    """One observable item in Step 13 full observable inventory."""

    obs_id: str = Field(..., description="Observable item id")
    modality: str = Field(..., description="visual/audio/tactile/odor/dynamic")
    object_name: str = Field(..., description="Observed object/entity")
    location_zone: str = Field(..., description="Spatial zone")
    time_slice: str = Field(..., description="Time slice")
    state: str = Field(..., description="Current state")
    state_change: str = Field(..., description="State transition")
    evidence: str = Field(..., description="Observable evidence")
    capture_method: str = Field(..., description="Capture method")
    source_refs: List[str] = Field(default_factory=list, description="Anchored sources")


class SceneAdaptiveModule(BaseModel):
    """Adaptive module for scene-specific special environment traits."""

    module_name: str = Field(..., description="Dynamic module name")
    why_needed: str = Field(..., description="Why module is required")
    observables: List[str] = Field(default_factory=list, description="Linked observable ids")
    construction_method: List[str] = Field(default_factory=list, description="How to build/realize this module")
    constraints: List[str] = Field(default_factory=list, description="Execution constraints")
    source_refs: List[str] = Field(default_factory=list, description="Anchored sources")


class Step13SceneEnvironmentSpec(BaseModel):
    """Step 13 scene environment spec with full observable inventory."""

    scene_id: str = Field(..., description="Scene id")
    scene_type_tags: List[str] = Field(default_factory=list, description="Open scene-type tags")
    scene_identity: str = Field(..., description="Scene identity statement")
    morphology_profile: str = Field(..., description="Landform/space morphology profile")
    color_system: SceneColorSystem = Field(..., description="Color system")
    seasonal_state: SceneSeasonalState = Field(..., description="Seasonal state")
    micro_weather_signature: str = Field(..., description="Micro weather signature")
    surrounding_environment_200m: str = Field(..., description="Surrounding environment within 200m")
    sensory_layer: SceneSensoryLayer = Field(..., description="Sensory layer")
    foreground_plan: str = Field(..., description="Foreground design")
    midground_plan: str = Field(..., description="Midground design")
    background_plan: str = Field(..., description="Background design")
    set_construction_recipe: SceneBuildRecipe = Field(..., description="Set build recipe")
    controllability_and_risks: List[str] = Field(default_factory=list, description="Controllability and risks")
    fallback_scene_strategy: str = Field(..., description="Fallback strategy")
    continuity_rules: List[str] = Field(default_factory=list, description="Continuity rules")
    adaptive_modules: List[SceneAdaptiveModule] = Field(default_factory=list, description="Scene-specific modules")
    observable_inventory: List[SceneObservableItem] = Field(
        default_factory=list,
        description="Full observable inventory",
    )
    source_refs: Dict[str, List[str]] = Field(default_factory=dict, description="Per-field source refs")


class Step13SelfCheck(BaseModel):
    """Step 13 scene-environment validation result."""

    has_scene_specs: bool = Field(..., description="Whether scene specs are generated")
    has_open_scene_tags: bool = Field(..., description="Whether open scene tags are present")
    has_full_observable_inventory: bool = Field(..., description="Whether observable inventory is full")
    has_zero_missing_observation: bool = Field(..., description="Whether observation fields are complete")
    has_state_timeline_per_observation: bool = Field(..., description="Whether each observation has timeline")
    has_capture_method_per_observation: bool = Field(..., description="Whether each observation has capture method")
    has_scene_specific_adaptive_modules: bool = Field(..., description="Whether scene-specific modules exist")
    has_executable_build_recipe: bool = Field(..., description="Whether build recipe is executable")
    has_full_source_traceability: bool = Field(..., description="Whether source refs are complete")
    passed: bool = Field(..., description="Whether Step13 passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")


class DialogueRiskFlags(BaseModel):
    """Step 14 per-line dialogue risk flags."""

    high_pressure_info_overload_risk: bool = Field(..., description="Whether this line risks high-pressure info overload")
    duplicate_revelation_risk: bool = Field(..., description="Whether this line repeats an existing reveal")
    preachy_dialogue_risk: bool = Field(..., description="Whether this line is preachy/value-lecturing")


class DialoguePlanMatrixRow(BaseModel):
    """Step 14 per-scene dialogue planning row."""

    scene_id: str = Field(..., description="Scene id")
    structure_task: str = Field(..., description="Structural task of this scene")
    audience_task: str = Field(..., description="Audience task of this scene")
    intensity_level: int = Field(..., ge=1, le=5, description="Scene intensity level")
    emotion_temperature: int = Field(..., ge=1, le=5, description="Audience emotion temperature")
    kip_targets: List[str] = Field(default_factory=list, description="KIP targets touched in this scene")
    speaker_turn_budget: Dict[str, int] = Field(default_factory=dict, description="Speaker turn budget map")
    high_pressure_single_payload_rule: bool = Field(..., description="Whether single-payload rule is enforced")
    source_refs: Dict[str, List[str]] = Field(default_factory=dict, description="Per-field source refs")


class DialogueLineSpec(BaseModel):
    """Step 14 line-level dialogue spec."""

    line_id: str = Field(..., description="Line id, e.g. S1-L01")
    beat_id: str = Field(..., description="Beat id: probe/escalation/commit")
    speaker: str = Field(..., description="Speaker id/name")
    utterance: str = Field(..., description="Utterance text")
    intent: str = Field(..., description="Intent: pressure/exchange/disguise/probe/defend")
    tactic: str = Field(..., description="Tactic used in this line")
    target: str = Field(..., description="Target of this line")
    subtext: str = Field(..., description="Subtext behind literal utterance")
    action_bind: str = Field(..., description="Action/prop/environment bind")
    info_function: str = Field(..., description="Information function: advance/mislead/confirm/reverse")
    emotion_delta: str = Field(..., description="Emotion delta indicator")
    risk_flags: DialogueRiskFlags = Field(..., description="Per-line risk flags")
    source_refs: Dict[str, List[str]] = Field(default_factory=dict, description="Cross-stage source refs")


class SceneDialogueCard(BaseModel):
    """Step 14 per-scene dialogue card."""

    scene_id: str = Field(..., description="Scene id")
    scene_goal: str = Field(..., description="Core scene goal in dialogue execution")
    forced_choice: str = Field(..., description="Forced choice this scene must land")
    lines: List[DialogueLineSpec] = Field(default_factory=list, description="Line-level dialogue specs")
    silence_point: str = Field(..., description="Designed silence/blank point")
    ending_hook: str = Field(..., description="Hook pushing next scene")
    source_refs: Dict[str, List[str]] = Field(default_factory=dict, description="Per-field source refs")


class LineSourceMapRow(BaseModel):
    """Step 14 line -> source_refs map row."""

    line_id: str = Field(..., description="Line id")
    scene_id: str = Field(..., description="Scene id")
    source_refs: List[str] = Field(default_factory=list, description="Flattened source refs")


class CrossStageBindingReport(BaseModel):
    """Step 14 cross-stage binding quality report."""

    scene_coverage_ok: bool = Field(..., description="Whether scene coverage is complete")
    line_level_binding_coverage: float = Field(..., ge=0.0, le=1.0, description="Line-level binding coverage ratio")
    missing_binding_items: List[str] = Field(default_factory=list, description="Missing binding items")


class Step10GateOverall(BaseModel):
    """Step 14 Step10-gate overall booleans."""

    has_post_climax_no_aftershock: bool = Field(..., description="Whether post-climax lacks aftershock")
    has_high_pressure_info_overload: bool = Field(..., description="Whether high-pressure info overload exists")
    has_duplicate_revelations: bool = Field(..., description="Whether duplicate revelations exist")
    has_preachy_dialogue: bool = Field(..., description="Whether preachy dialogue exists")


class Step10GateSceneRow(BaseModel):
    """Step 14 Step10-gate per-scene row."""

    scene_id: str = Field(..., description="Scene id")
    has_post_climax_no_aftershock: bool = Field(..., description="Scene-level aftershock risk")
    has_high_pressure_info_overload: bool = Field(..., description="Scene-level overload risk")
    has_duplicate_revelations: bool = Field(..., description="Scene-level duplicate reveal risk")
    has_preachy_dialogue: bool = Field(..., description="Scene-level preachy dialogue risk")
    evidence: List[str] = Field(default_factory=list, description="Evidence for gate judgement")


class Step10GateReport(BaseModel):
    """Step 14 Step10 gate report."""

    overall: Step10GateOverall = Field(..., description="Overall Step10 gate booleans")
    scene_level: List[Step10GateSceneRow] = Field(default_factory=list, description="Per-scene gate rows")


class DialogueRewriteAction(BaseModel):
    """Step 14 targeted rewrite action for failed gates."""

    line_id: str = Field(..., description="Line id to revise")
    failed_gate: str = Field(..., description="Failed gate key")
    rewrite_instruction: str = Field(..., description="Rewrite instruction")
    before: str = Field(..., description="Before text")
    after: str = Field(..., description="After text")


class Step14SelfCheck(BaseModel):
    """Step 14 dialogue orchestration validation result."""

    has_multi_scene_coverage: bool = Field(..., description="Whether all expected scenes are covered")
    has_line_level_source_refs: bool = Field(..., description="Whether each line has source refs")
    has_full_upstream_binding: bool = Field(..., description="Whether upstream binding is complete")
    has_scene_id_consistent_binding: bool = Field(..., description="Whether scene-id binding is consistent")
    has_no_unanchored_dialogue: bool = Field(..., description="Whether no unanchored dialogue exists")
    has_no_cross_stage_conflict: bool = Field(..., description="Whether dialogue conflicts with upstream artifacts")
    has_post_climax_no_aftershock: bool = Field(..., description="Step10 gate bool")
    has_high_pressure_info_overload: bool = Field(..., description="Step10 gate bool")
    has_duplicate_revelations: bool = Field(..., description="Step10 gate bool")
    has_preachy_dialogue: bool = Field(..., description="Step10 gate bool")
    passed: bool = Field(..., description="Whether Step14 passes")
    notes: List[str] = Field(default_factory=list, description="Self-check notes")
    retry_suggestions: List[str] = Field(default_factory=list, description="Retry suggestions")
