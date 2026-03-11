"""
Step 11 model-only self-check for character-generation quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import CharacterGenerationSpec, Step11SelfCheck
from .character_builder import HUMAN_MODULE_ORDER, UNIVERSAL_MODULE_ORDER
from .utils import clean_text, parse_json_object


class CharacterSpecSelfChecker:
    """Model-only self-check for Step11 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("character_spec_self_checker")

    def evaluate(self, *, character_specs: Sequence[CharacterGenerationSpec]) -> Step11SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step11SelfCheck,
                note="Production mode: Step11 checker skipped.",
            )

        if not character_specs:
            return Step11SelfCheck(
                has_character_specs=False,
                has_required_modules=False,
                has_observable_layers=False,
                has_step_trace_anchoring=False,
                has_executable_details=False,
                passed=False,
                notes=["Step11 关键产物为空，无法执行模型自检。"],
                retry_suggestions=["先生成角色规格书，再执行 Step11 自检。"],
            )

        system_prompt = self._prompt_manager.get("character_spec_self_checker")
        user_prompt = (
            "请对以下 Step11 产出执行角色规格书质量检测：\n"
            f"{json.dumps(self._payload(character_specs=character_specs), ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return Step11SelfCheck(
                has_character_specs=False,
                has_required_modules=False,
                has_observable_layers=False,
                has_step_trace_anchoring=False,
                has_executable_details=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step11，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)

        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(*, character_specs: Sequence[CharacterGenerationSpec]) -> dict:
        return {
            "payload_mode": "compact_step11_character_specs_v1",
            "required_module_sets": {
                "human_12": list(HUMAN_MODULE_ORDER),
                "universal_14": list(UNIVERSAL_MODULE_ORDER),
            },
            "character_specs": [
                {
                    "character_id": spec.character_id,
                    "entity_name": spec.entity_name,
                    "entity_type": spec.entity_type,
                    "profile_mode": spec.profile_mode.value,
                    "identity_summary": spec.identity_summary,
                    "anchor_from_steps": list(spec.anchor_from_steps),
                    "production_handoff_count": len(spec.production_handoff),
                    "risk_note_count": len(spec.risk_notes),
                    "module_codes": [module.module_code for module in spec.modules],
                    "module_checks": [
                        {
                            "module_code": module.module_code,
                            "has_executable_details": bool(module.executable_details),
                            "has_visual": bool(module.observable_visual),
                            "has_audio": bool(module.observable_audio),
                            "has_interaction": bool(module.observable_interaction),
                            "source_ref_count": len(module.source_refs),
                            "sample_source_refs": list(module.source_refs[:2]),
                        }
                        for module in spec.modules
                    ],
                }
                for spec in character_specs
            ],
        }

    @staticmethod
    def _parse(raw: object) -> Step11SelfCheck:
        if not isinstance(raw, dict):
            return Step11SelfCheck(
                has_character_specs=False,
                has_required_modules=False,
                has_observable_layers=False,
                has_step_trace_anchoring=False,
                has_executable_details=False,
                passed=False,
                notes=["模型未返回可解析的自检结构。"],
                retry_suggestions=["按 JSON 结构输出 self_check，再重试。"],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            return text in ("true", "1", "yes", "y", "是", "通过")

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
            retry_suggestions = ["按失败项补齐 Step11 产物后重试。"]

        return Step11SelfCheck(
            has_character_specs=to_bool(raw.get("has_character_specs")),
            has_required_modules=to_bool(raw.get("has_required_modules")),
            has_observable_layers=to_bool(raw.get("has_observable_layers")),
            has_step_trace_anchoring=to_bool(raw.get("has_step_trace_anchoring")),
            has_executable_details=to_bool(raw.get("has_executable_details")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
