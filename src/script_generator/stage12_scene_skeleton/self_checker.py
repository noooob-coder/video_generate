"""
Step 12 model-only self-check for strict source-anchored scene skeletons.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import SceneMatrixRow, Step12SceneSkeletonCard, Step12SelfCheck
from .builder import KEY_SOURCE_FIELDS, REQUIRED_SOURCE_RULES
from .utils import clean_text, parse_json_object, unique_keep_order


class Step12SceneSkeletonSelfChecker:
    """Model-only self-check for Step12 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("step12_scene_skeleton_self_checker")

    def evaluate(
        self,
        *,
        scene_cards: Sequence[Step12SceneSkeletonCard],
        scenes: Sequence[SceneMatrixRow],
    ) -> Step12SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step12SelfCheck,
                note="Production mode: Step12 checker skipped.",
            )

        if not scene_cards or not scenes:
            return Step12SelfCheck(
                has_multi_scene_coverage=False,
                has_required_card_fields=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_result_cost_hook=False,
                has_source_refs_per_key_field=False,
                has_cross_step_anchoring=False,
                passed=False,
                notes=["Step12 critical artifacts are empty."],
                retry_suggestions=["Generate multi-scene cards first, then run Step12 self-check."],
            )

        system_prompt = self._prompt_manager.get("step12_scene_skeleton_self_checker")
        user_prompt = (
            "Please evaluate Step12 scene skeleton output:\n"
            f"{json.dumps(self._payload(scene_cards=scene_cards, scenes=scenes), ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return Step12SelfCheck(
                has_multi_scene_coverage=False,
                has_required_card_fields=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_result_cost_hook=False,
                has_source_refs_per_key_field=False,
                has_cross_step_anchoring=False,
                passed=False,
                notes=["Step12 self-check model invocation failed."],
                retry_suggestions=["Retry Step12 self-check."],
            )

        if not isinstance(response, str):
            response = str(response)

        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(
        *,
        scene_cards: Sequence[Step12SceneSkeletonCard],
        scenes: Sequence[SceneMatrixRow],
    ) -> dict:
        expected_scene_ids = [clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)]
        return {
            "expected_scene_ids": expected_scene_ids,
            "required_source_rules": REQUIRED_SOURCE_RULES,
            "key_source_fields": KEY_SOURCE_FIELDS,
            "scene_skeleton_cards": [x.model_dump(mode="json") for x in scene_cards],
        }

    @staticmethod
    def _parse(raw: object) -> Step12SelfCheck:
        if not isinstance(raw, dict):
            return Step12SelfCheck(
                has_multi_scene_coverage=False,
                has_required_card_fields=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_result_cost_hook=False,
                has_source_refs_per_key_field=False,
                has_cross_step_anchoring=False,
                passed=False,
                notes=["Model did not return a valid self_check object."],
                retry_suggestions=["Return strict JSON with `self_check`."],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            return text in ("true", "1", "yes", "y", "是", "通过")

        notes = raw.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes = unique_keep_order([clean_text(str(x)) for x in notes if clean_text(str(x))])
        if not notes:
            notes = ["Model did not provide explicit notes."]

        retry_suggestions = raw.get("retry_suggestions")
        if not isinstance(retry_suggestions, list):
            retry_suggestions = []
        retry_suggestions = unique_keep_order(
            [clean_text(str(x)) for x in retry_suggestions if clean_text(str(x))]
        )
        if not retry_suggestions:
            retry_suggestions = ["Repair failed fields and regenerate Step12 cards."]

        return Step12SelfCheck(
            has_multi_scene_coverage=to_bool(raw.get("has_multi_scene_coverage")),
            has_required_card_fields=to_bool(raw.get("has_required_card_fields")),
            has_three_step_actions=to_bool(raw.get("has_three_step_actions")),
            has_hard_choices=to_bool(raw.get("has_hard_choices")),
            has_result_cost_hook=to_bool(raw.get("has_result_cost_hook")),
            has_source_refs_per_key_field=to_bool(raw.get("has_source_refs_per_key_field")),
            has_cross_step_anchoring=to_bool(raw.get("has_cross_step_anchoring")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
