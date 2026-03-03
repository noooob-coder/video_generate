"""
Step 9 model-only self-check for expression-system quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    ExpressionConsistencyReport,
    GlobalExpressionRules,
    InformationReleaseRow,
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SegmentExpressionStrategyRow,
    Step9SelfCheck,
)
from .utils import clean_text, parse_json_object


class ExpressionSystemSelfChecker:
    """Model-only self-check for Step9 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("expression_system_self_checker")

    def evaluate(
        self,
        *,
        global_rules: Optional[GlobalExpressionRules],
        segment_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> Step9SelfCheck:
        if global_rules is None or not scene_expression_sheets:
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
                passed=False,
                notes=["Step9 关键产物为空，无法执行模型自检。"],
                retry_suggestions=["先生成全局规则与逐场表达说明书，再执行 Step9 自检。"],
            )

        system_prompt = self._prompt_manager.get("expression_system_self_checker")
        user_prompt = (
            "请对以下 Step9 产出执行表达系统质量检测：\n"
            f"{json.dumps(self._payload(global_rules=global_rules, segment_strategies=segment_strategies, scene_expression_sheets=scene_expression_sheets, consistency_report=consistency_report, intensity_rows=intensity_rows, information_release_table=information_release_table), ensure_ascii=False)}\n"
        )
        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step9，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        parsed = self._parse(payload.get("self_check"))
        return self._enforce_step10_alignment_gates(
            parsed=parsed,
            scene_expression_sheets=scene_expression_sheets,
            consistency_report=consistency_report,
            intensity_rows=intensity_rows,
            information_release_table=information_release_table,
        )

    @staticmethod
    def _payload(
        *,
        global_rules: Optional[GlobalExpressionRules],
        segment_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> dict:
        return {
            "global_expression_rules": global_rules.model_dump(mode="json") if global_rules else None,
            "segment_expression_strategies": [x.model_dump(mode="json") for x in segment_strategies],
            "scene_expression_sheets": [x.model_dump(mode="json") for x in scene_expression_sheets],
            "consistency_report": consistency_report.model_dump(mode="json") if consistency_report else None,
            "intensity_rows": [x.model_dump(mode="json") for x in intensity_rows],
            "information_release_table": [x.model_dump(mode="json") for x in information_release_table],
        }

    @staticmethod
    def _parse(raw: object) -> Step9SelfCheck:
        if not isinstance(raw, dict):
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
                passed=False,
                notes=["模型未返回可解析的自检结构。"],
                retry_suggestions=["按 JSON 结构输出 self_check，再重试。"],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            if text in ("true", "1", "yes", "y", "是", "通过"):
                return True
            if text in ("false", "0", "no", "n", "否", "未通过"):
                return False
            return False

        notes = raw.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes = [clean_text(str(x)) for x in notes if clean_text(str(x))]

        retry_suggestions = raw.get("retry_suggestions")
        if not isinstance(retry_suggestions, list):
            retry_suggestions = []
        retry_suggestions = [clean_text(str(x)) for x in retry_suggestions if clean_text(str(x))]

        if not notes:
            notes = ["模型未提供说明。"]
        if not retry_suggestions:
            retry_suggestions = ["按失败项补齐 Step9 四项产物后重试。"]

        return Step9SelfCheck(
            has_global_rules=to_bool(raw.get("has_global_rules")),
            has_segment_strategies=to_bool(raw.get("has_segment_strategies")),
            has_scene_expression_sheets=to_bool(raw.get("has_scene_expression_sheets")),
            has_consistency_report=to_bool(raw.get("has_consistency_report")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @classmethod
    def _enforce_step10_alignment_gates(
        cls,
        *,
        parsed: Step9SelfCheck,
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> Step9SelfCheck:
        blockers: list[str] = []
        if cls._has_high_pressure_info_overload(scene_expression_sheets, intensity_rows):
            blockers.append("存在高压信息超载风险（Step9 场景表达仍在高压场承载解释型信息）。")
        if cls._has_duplicate_revelations(scene_expression_sheets, information_release_table):
            blockers.append("存在重复揭示风险（同一 KIP/同一认知结论在多处重复宣告）。")
        if cls._has_preachy_dialogue(scene_expression_sheets, consistency_report):
            blockers.append("存在说教风险（对白规则或主题说明偏向观点宣讲）。")

        if not blockers:
            return parsed

        notes = list(parsed.notes)
        notes.append("触发 Step9 前置对齐门槛：需先满足 Step10 三项风险标准。")
        notes.extend(blockers)

        retry_suggestions = list(parsed.retry_suggestions)
        retry_suggestions.extend(
            [
                "重写高压场表达：高强度场仅保留一个主证据载体，移除解释型对白。",
                "重排 KIP 与场景绑定：同一 KIP 不要在多场重复同型揭示，改为递进信息差。",
                "对白规则改为施压/交换/伪装，不写价值判断与主题宣讲句。",
            ]
        )

        return Step9SelfCheck(
            has_global_rules=parsed.has_global_rules,
            has_segment_strategies=parsed.has_segment_strategies,
            has_scene_expression_sheets=parsed.has_scene_expression_sheets,
            has_consistency_report=parsed.has_consistency_report,
            passed=False,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @classmethod
    def _has_high_pressure_info_overload(
        cls,
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        intensity_rows: Sequence[SceneIntensityScore],
    ) -> bool:
        high_pressure_scene_ids = {
            x.scene_id.strip()
            for x in intensity_rows
            if str(x.scene_id or "").strip() and (x.risk_level >= 4 or x.combined_score >= 16)
        }
        if not high_pressure_scene_ids:
            return False
        for row in scene_expression_sheets:
            sid = row.scene_id.strip()
            if sid not in high_pressure_scene_ids:
                continue
            if row.information_carrier.strip() == "口述说明":
                return True
            if cls._looks_multi_claim(row.credibility_basis):
                return True
            if cls._contains_expository_signal(row.dialogue_rule) and not cls._contains_anti_preachy_signal(row.dialogue_rule):
                return True
        return False

    @classmethod
    def _has_duplicate_revelations(
        cls,
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> bool:
        seen_scene_kip_carrier = set()
        for row in scene_expression_sheets:
            kip_key = cls._normalize_text(row.kip_reference)
            carrier_key = cls._normalize_text(row.information_carrier)
            if not kip_key or kip_key == cls._normalize_text("未显式标注"):
                continue
            key = f"{kip_key}|{carrier_key}"
            if key in seen_scene_kip_carrier:
                return True
            seen_scene_kip_carrier.add(key)

        seen_release = set()
        for row in information_release_table:
            key = f"{cls._normalize_text(row.audience_cognitive_state)}|{cls._normalize_text(row.post_release_change)}"
            if key in seen_release:
                return True
            seen_release.add(key)
        return False

    @classmethod
    def _has_preachy_dialogue(
        cls,
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
    ) -> bool:
        for row in scene_expression_sheets:
            if cls._contains_preachy_signal(row.dialogue_rule):
                return True
        if consistency_report is None:
            return False
        pool = [consistency_report.theme_subtlety_note, *list(consistency_report.key_risks)]
        return any(cls._contains_preachy_signal(x) for x in pool)

    @classmethod
    def _contains_preachy_signal(cls, text: str) -> bool:
        content = str(text or "").strip()
        if not content:
            return False
        if cls._contains_anti_preachy_signal(content):
            return False
        normalized = cls._normalize_text(content)
        markers = (
            "讲道理",
            "价值判断",
            "观点宣讲",
            "主题阐释",
            "教育观众",
            "正确答案",
            "应该相信",
            "必须相信",
            "说教",
        )
        return any(marker in normalized for marker in markers)

    @classmethod
    def _contains_expository_signal(cls, text: str) -> bool:
        normalized = cls._normalize_text(text)
        markers = (
            "解释背景",
            "解释规则",
            "规则说明",
            "口述说明",
            "旁白说明",
            "主题阐释",
            "价值判断",
        )
        return any(marker in normalized for marker in markers)

    @classmethod
    def _contains_anti_preachy_signal(cls, text: str) -> bool:
        normalized = cls._normalize_text(text)
        markers = (
            "避免说教",
            "禁止说教",
            "不说教",
            "未说教",
            "避免解释",
            "禁止解释",
            "不做解释",
            "移除说教",
            "删除说教",
        )
        return any(marker in normalized for marker in markers)

    @staticmethod
    def _looks_multi_claim(text: str) -> bool:
        content = str(text or "").strip()
        if not content:
            return False
        markers = ("并且", "同时", "以及", "另外", "；", ";", "、")
        return any(marker in content for marker in markers)

    @staticmethod
    def _normalize_text(text: str) -> str:
        normalized = str(text or "").strip().lower()
        for token in (" ", "，", ",", "。", ".", "：", ":", "！", "!", "？", "?", "；", ";", "、", "\n", "\t"):
            normalized = normalized.replace(token, "")
        return normalized
