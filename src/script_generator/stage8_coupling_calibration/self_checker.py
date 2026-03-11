"""
Step 8 model-only self-check for coupling calibration quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import (
    ClimaxStructureConfirmation,
    HighPressureLoadFixEntry,
    InfoMisalignmentDesignEntry,
    PeakAlignmentReport,
    RetreatEmotionSyncEntry,
    SceneOverviewMatrixRow,
    Step8SelfCheck,
    ThemeCouplingNote,
)
from .utils import clean_text, parse_json_object


class CouplingCalibrationSelfChecker:
    """Model-only self-check for Step8 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("coupling_self_checker")

    def evaluate(
        self,
        *,
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
        high_pressure_load_fixes: Sequence[HighPressureLoadFixEntry],
        retreat_emotion_sync_records: Sequence[RetreatEmotionSyncEntry],
        info_misalignment_design: Sequence[InfoMisalignmentDesignEntry],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        climax_structure_confirmation: Optional[ClimaxStructureConfirmation],
    ) -> Step8SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step8SelfCheck,
                note="Production mode: Step8 checker skipped.",
            )

        if not scene_overview_matrix:
            return Step8SelfCheck(
                has_overview_matrix=False,
                has_peak_alignment=False,
                has_high_pressure_fixes=False,
                has_retreat_emotion_sync=False,
                has_info_misalignment_design=False,
                has_theme_coupling=False,
                has_climax_confirmation=False,
                passed=False,
                notes=["场景总览矩阵为空，无法执行 Step8 自检。"],
                retry_suggestions=["先生成完整场景总览矩阵，再执行耦合校准。"],
            )

        system_prompt = self._prompt_manager.get("coupling_self_checker")
        user_prompt = (
            "请对以下 Step8 产出执行耦合校准质量检测：\n"
            f"{json.dumps(self._payload(scene_overview_matrix=scene_overview_matrix, peak_alignment_report=peak_alignment_report, high_pressure_load_fixes=high_pressure_load_fixes, retreat_emotion_sync_records=retreat_emotion_sync_records, info_misalignment_design=info_misalignment_design, theme_coupling_notes=theme_coupling_notes, climax_structure_confirmation=climax_structure_confirmation), ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step8SelfCheck(
                has_overview_matrix=False,
                has_peak_alignment=False,
                has_high_pressure_fixes=False,
                has_retreat_emotion_sync=False,
                has_info_misalignment_design=False,
                has_theme_coupling=False,
                has_climax_confirmation=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step8，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(
        *,
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
        high_pressure_load_fixes: Sequence[HighPressureLoadFixEntry],
        retreat_emotion_sync_records: Sequence[RetreatEmotionSyncEntry],
        info_misalignment_design: Sequence[InfoMisalignmentDesignEntry],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        climax_structure_confirmation: Optional[ClimaxStructureConfirmation],
    ) -> dict:
        return {
            "scene_overview_matrix": [x.model_dump(mode="json") for x in scene_overview_matrix],
            "peak_alignment_report": peak_alignment_report.model_dump(mode="json") if peak_alignment_report else None,
            "high_pressure_load_fixes": [x.model_dump(mode="json") for x in high_pressure_load_fixes],
            "retreat_emotion_sync_records": [x.model_dump(mode="json") for x in retreat_emotion_sync_records],
            "info_misalignment_design": [x.model_dump(mode="json") for x in info_misalignment_design],
            "theme_coupling_notes": [x.model_dump(mode="json") for x in theme_coupling_notes],
            "climax_structure_confirmation": climax_structure_confirmation.model_dump(mode="json")
            if climax_structure_confirmation
            else None,
        }

    @staticmethod
    def _parse(raw: object) -> Step8SelfCheck:
        if not isinstance(raw, dict):
            return Step8SelfCheck(
                has_overview_matrix=False,
                has_peak_alignment=False,
                has_high_pressure_fixes=False,
                has_retreat_emotion_sync=False,
                has_info_misalignment_design=False,
                has_theme_coupling=False,
                has_climax_confirmation=False,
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
            retry_suggestions = ["按失败项补齐 Step8 七项产物后重试。"]

        return Step8SelfCheck(
            has_overview_matrix=to_bool(raw.get("has_overview_matrix")),
            has_peak_alignment=to_bool(raw.get("has_peak_alignment")),
            has_high_pressure_fixes=to_bool(raw.get("has_high_pressure_fixes")),
            has_retreat_emotion_sync=to_bool(raw.get("has_retreat_emotion_sync")),
            has_info_misalignment_design=to_bool(raw.get("has_info_misalignment_design")),
            has_theme_coupling=to_bool(raw.get("has_theme_coupling")),
            has_climax_confirmation=to_bool(raw.get("has_climax_confirmation")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
