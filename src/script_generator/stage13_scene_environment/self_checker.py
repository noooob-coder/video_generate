"""
Step13 model-only self-check for scene environment specs.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import Step13SceneEnvironmentSpec, Step13SelfCheck
from .builder import STEP13_KEY_SOURCE_FIELDS, STEP13_REQUIRED_SOURCE_RULES
from .utils import clean_text, parse_json_object, unique_keep_order


class Step13SceneEnvironmentSelfChecker:
    """Model-only quality check for Step13 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("step13_scene_environment_self_checker")

    def evaluate(
        self,
        *,
        scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        expected_scene_ids: Sequence[str],
    ) -> Step13SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step13SelfCheck,
                note="Production mode: Step13 checker skipped.",
            )

        if not scene_environment_specs or not expected_scene_ids:
            return Step13SelfCheck(
                has_scene_specs=False,
                has_open_scene_tags=False,
                has_full_observable_inventory=False,
                has_zero_missing_observation=False,
                has_state_timeline_per_observation=False,
                has_capture_method_per_observation=False,
                has_scene_specific_adaptive_modules=False,
                has_executable_build_recipe=False,
                has_full_source_traceability=False,
                passed=False,
                notes=["Step13 critical artifacts are empty."],
                retry_suggestions=["Generate Step13 scene environment specs first."],
            )

        system_prompt = self._prompt_manager.get("step13_scene_environment_self_checker")
        user_prompt = (
            "Please evaluate Step13 scene environment specs:\n"
            f"{json.dumps(self._payload(scene_environment_specs, expected_scene_ids), ensure_ascii=False)}\n"
        )
        try:
            response = self._llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return Step13SelfCheck(
                has_scene_specs=False,
                has_open_scene_tags=False,
                has_full_observable_inventory=False,
                has_zero_missing_observation=False,
                has_state_timeline_per_observation=False,
                has_capture_method_per_observation=False,
                has_scene_specific_adaptive_modules=False,
                has_executable_build_recipe=False,
                has_full_source_traceability=False,
                passed=False,
                notes=["Step13 self-check model invocation failed."],
                retry_suggestions=["Retry Step13 self-check."],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(
        scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        expected_scene_ids: Sequence[str],
    ) -> dict:
        return {
            "expected_scene_ids": [clean_text(x) for x in expected_scene_ids if clean_text(x)],
            "required_source_rules": STEP13_REQUIRED_SOURCE_RULES,
            "key_source_fields": STEP13_KEY_SOURCE_FIELDS,
            "scene_environment_specs": [x.model_dump(mode="json") for x in scene_environment_specs],
        }

    @staticmethod
    def _parse(raw: object) -> Step13SelfCheck:
        if not isinstance(raw, dict):
            return Step13SelfCheck(
                has_scene_specs=False,
                has_open_scene_tags=False,
                has_full_observable_inventory=False,
                has_zero_missing_observation=False,
                has_state_timeline_per_observation=False,
                has_capture_method_per_observation=False,
                has_scene_specific_adaptive_modules=False,
                has_executable_build_recipe=False,
                has_full_source_traceability=False,
                passed=False,
                notes=["Model did not return a valid self_check object."],
                retry_suggestions=["Return strict JSON with self_check."],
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
            retry_suggestions = ["Repair failed Step13 fields and regenerate scene environment specs."]

        return Step13SelfCheck(
            has_scene_specs=to_bool(raw.get("has_scene_specs")),
            has_open_scene_tags=to_bool(raw.get("has_open_scene_tags")),
            has_full_observable_inventory=to_bool(raw.get("has_full_observable_inventory")),
            has_zero_missing_observation=to_bool(raw.get("has_zero_missing_observation")),
            has_state_timeline_per_observation=to_bool(raw.get("has_state_timeline_per_observation")),
            has_capture_method_per_observation=to_bool(raw.get("has_capture_method_per_observation")),
            has_scene_specific_adaptive_modules=to_bool(raw.get("has_scene_specific_adaptive_modules")),
            has_executable_build_recipe=to_bool(raw.get("has_executable_build_recipe")),
            has_full_source_traceability=to_bool(raw.get("has_full_source_traceability")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
