"""
Step 6 (1-4): extract cognitive objects and KIPs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    AudienceFunctionTag,
    CharacterMatrixRole,
    CognitiveObjectEntry,
    CognitiveObjectType,
    ConflictRealitySliceMatrix,
    InformationKIP,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneConflictAxis,
    SceneIntensityScore,
    SceneMatrixRow,
)
from ..prompt_trace_projection import compact_step1_core
from .utils import clean_text, kip_id_key, parse_enum, parse_json_object


@dataclass(frozen=True)
class KIPExtractionResult:
    cognitive_objects: list[CognitiveObjectEntry]
    kips: list[InformationKIP]


class InformationKIPExtractor:
    """Use LLM to extract Step6 cognitive object list and KIPs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("information_kip_extractor")

    def extract(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> KIPExtractionResult:
        if not scenes:
            return KIPExtractionResult(cognitive_objects=[], kips=[])

        system_prompt = self._prompt_manager.get("information_kip_extractor")
        user_prompt = self._build_user_prompt(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            axes=axes,
            scenes=scenes,
            intensity_rows=intensity_rows,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return KIPExtractionResult(cognitive_objects=[], kips=[])

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        cognitive_objects = self._parse_cognitive_objects(payload.get("cognitive_objects"))
        kips = self._parse_kips(payload.get("kips"))

        if not cognitive_objects and kips:
            cognitive_objects = self._derive_objects_from_kips(kips)

        return KIPExtractionResult(cognitive_objects=cognitive_objects, kips=kips)

    def _build_user_prompt(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "user_input": clean_text(user_input),
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
                conflict_matrix=conflict_matrix,
            ),
            "character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "stance": x.stance,
                    "actionable_goal": x.actionable_goal,
                    "desire": x.desire,
                    "fear": x.fear,
                    "antagonist": x.antagonist,
                    "ally": x.ally,
                    "trigger": x.trigger,
                    "escalation_action": x.escalation_action,
                }
                for x in character_matrix
            ],
            "axes": [
                {
                    "axis_id": x.axis_id,
                    "axis_statement": x.axis_statement,
                    "source_type": x.source_type.value,
                    "burst_condition": x.burst_condition,
                }
                for x in axes
            ],
            "scenes": [
                {
                    "scene_id": x.scene_id,
                    "participants": list(x.participants),
                    "forced_chooser": x.forced_chooser,
                    "time_pressure": x.time_pressure,
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "info_rearrangement": x.info_rearrangement,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                    "irreversibility": x.irreversibility,
                    "time_pressure": x.time_pressure,
                    "impact_scope": x.impact_scope,
                }
                for x in intensity_rows
            ],
            "main_chain": list(main_chain),
        }
        text = (
            "请基于以下 Step1-Step5 产出，提取 Step6 的认知对象清单与 KIP 列表。\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        if revision_notes:
            text += (
                "\n上一轮自检修改建议（本轮优先修复）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )
        return text

    @staticmethod
    def _parse_cognitive_objects(raw: object) -> List[CognitiveObjectEntry]:
        if not isinstance(raw, list):
            return []
        out: List[CognitiveObjectEntry] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            obj_type = parse_enum(CognitiveObjectType, item.get("object_type"))
            description = clean_text(str(item.get("description", "")))
            if not obj_type or not description:
                continue
            key = (obj_type.value, description)
            if key in seen:
                continue
            seen.add(key)
            out.append(CognitiveObjectEntry(object_type=obj_type, description=description))
        return out

    @staticmethod
    def _parse_kips(raw: object) -> List[InformationKIP]:
        if not isinstance(raw, list):
            return []
        out: List[InformationKIP] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            kip_id = clean_text(str(item.get("kip_id", "")))
            if not kip_id or kip_id in seen:
                continue
            cognitive_object = parse_enum(CognitiveObjectType, item.get("cognitive_object"))
            function_tag = parse_enum(AudienceFunctionTag, item.get("function_tag"))
            cognition_shift = clean_text(str(item.get("cognition_shift", "")))
            audience_question = clean_text(str(item.get("audience_question", "")))
            if not cognitive_object or not function_tag:
                continue
            if not cognition_shift or not audience_question:
                continue
            seen.add(kip_id)
            out.append(
                InformationKIP(
                    kip_id=kip_id,
                    cognition_shift=cognition_shift,
                    cognitive_object=cognitive_object,
                    function_tag=function_tag,
                    audience_question=audience_question,
                )
            )
        out.sort(key=lambda x: kip_id_key(x.kip_id))
        return out

    @staticmethod
    def _derive_objects_from_kips(kips: Sequence[InformationKIP]) -> List[CognitiveObjectEntry]:
        out: List[CognitiveObjectEntry] = []
        seen_types = set()
        for kip in kips:
            t = kip.cognitive_object
            if t in seen_types:
                continue
            seen_types.add(t)
            description = clean_text(kip.cognition_shift) or clean_text(kip.audience_question)
            out.append(CognitiveObjectEntry(object_type=t, description=description))
        return out
