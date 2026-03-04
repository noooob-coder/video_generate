"""
Step 6 (5-9): build final information-release table.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    AudienceKnowledgeMode,
    InformationKIP,
    InformationReleaseRow,
    KIPQuestionMapRow,
    MisleadOverturnRow,
    SceneIntensityScore,
    SceneMatrixRow,
)
from .utils import clean_text, kip_id_key, parse_enum, parse_json_object


class InformationReleaseTableBuilder:
    """Use LLM to complete Step6 information-release rows."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("information_release_builder")

    def build(
        self,
        *,
        kips: Sequence[InformationKIP],
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[List[InformationReleaseRow], List[KIPQuestionMapRow], List[MisleadOverturnRow]]:
        kips = list(kips)
        if not kips:
            return [], [], []

        system_prompt = self._prompt_manager.get("information_release_builder")
        user_prompt = self._build_user_prompt(
            kips=kips,
            scenes=scenes,
            intensity_rows=intensity_rows,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return [], [], []

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        rows = self._parse_rows(payload, kips)
        if not rows:
            return [], [], []

        question_map = self._build_question_map(rows)
        mislead_map = self._build_mislead_map(rows)
        return rows, question_map, mislead_map

    def _build_user_prompt(
        self,
        *,
        kips: Sequence[InformationKIP],
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "kips": [x.model_dump(mode="json") for x in kips],
            "scenes": [x.model_dump(mode="json") for x in scenes],
            "intensity_rows": [x.model_dump(mode="json") for x in intensity_rows],
            "main_chain": list(main_chain),
        }
        text = (
            "请基于 KIP 列表和 Step3/Step5 信息，生成完整的信息释放表。\n"
            "本轮硬约束（必须满足）：\n"
            "1) 每个 KIP 恰好一行，且 audience_cognitive_state / post_release_change 必须是单行单结论。\n"
            "2) 强度5行禁止口述说明，并且 audience_cognitive_state / post_release_change 禁止出现 并且/同时/以及/另外/；/、。\n"
            "3) 每行 post_release_change 必须写成：<结构关键词>：从X到Y；关键词仅可用 选择/退路/风险/关系/权力/依赖/立场。\n"
            "4) 输出前请先自行检查并回改不合格行，再输出最终 JSON。\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        if revision_notes:
            text += (
                "\n上一轮自检修改建议（本轮优先修复）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )
        return text

    def _parse_rows(self, payload: dict, kips: Sequence[InformationKIP]) -> List[InformationReleaseRow]:
        raw_rows = payload.get("rows")
        if not isinstance(raw_rows, list):
            raw_rows = payload.get("information_release_table")
        if not isinstance(raw_rows, list):
            return []

        kip_map: Dict[str, InformationKIP] = {x.kip_id: x for x in kips}
        out: List[InformationReleaseRow] = []
        seen = set()
        for item in raw_rows:
            if not isinstance(item, dict):
                continue
            kip_id = clean_text(str(item.get("kip_id", "")))
            if kip_id not in kip_map or kip_id in seen:
                continue
            seen.add(kip_id)
            kip = kip_map[kip_id]

            cognitive_object = kip.cognitive_object
            function_tag = kip.function_tag
            audience_question = clean_text(str(item.get("audience_question", ""))) or kip.audience_question
            knowledge_mode = parse_enum(AudienceKnowledgeMode, item.get("knowledge_mode"))
            audience_cognitive_state = clean_text(str(item.get("audience_cognitive_state", "")))
            expectation_direction = clean_text(str(item.get("expectation_direction", "")))
            emotional_tension = clean_text(str(item.get("emotional_tension", "")))
            judgment_stance = clean_text(str(item.get("judgment_stance", "")))
            blocking_mechanism = clean_text(str(item.get("blocking_mechanism", "")))
            release_carrier = clean_text(str(item.get("release_carrier", "")))
            intensity_position = clean_text(str(item.get("intensity_position", "")))
            placement_purpose = clean_text(str(item.get("placement_purpose", "")))
            mislead_basis = clean_text(str(item.get("mislead_basis", "")))
            overturn_basis = clean_text(str(item.get("overturn_basis", "")))
            post_release_change = clean_text(str(item.get("post_release_change", "")))

            if not knowledge_mode:
                continue
            if not audience_question:
                continue
            if not audience_cognitive_state:
                continue
            if not expectation_direction:
                continue
            if not emotional_tension:
                continue
            if not judgment_stance:
                continue
            if not blocking_mechanism:
                continue
            if not release_carrier:
                continue
            if not intensity_position:
                continue
            if not placement_purpose:
                continue
            if not post_release_change:
                continue

            out.append(
                InformationReleaseRow(
                    kip_id=kip_id,
                    cognitive_object=cognitive_object,
                    function_tag=function_tag,
                    audience_question=audience_question,
                    knowledge_mode=knowledge_mode,
                    audience_cognitive_state=audience_cognitive_state,
                    expectation_direction=expectation_direction,
                    emotional_tension=emotional_tension,
                    judgment_stance=judgment_stance,
                    blocking_mechanism=blocking_mechanism,
                    release_carrier=release_carrier,
                    intensity_position=intensity_position,
                    placement_purpose=placement_purpose,
                    mislead_basis=mislead_basis,
                    overturn_basis=overturn_basis,
                    post_release_change=post_release_change,
                )
            )

        if len(out) != len(kips):
            return []
        out.sort(key=lambda x: kip_id_key(x.kip_id))
        return out

    @staticmethod
    def _build_question_map(rows: Sequence[InformationReleaseRow]) -> List[KIPQuestionMapRow]:
        out: List[KIPQuestionMapRow] = []
        for row in rows:
            out.append(
                KIPQuestionMapRow(
                    kip_id=row.kip_id,
                    audience_question=row.audience_question,
                    expected_direction=row.expectation_direction,
                )
            )
        return out

    @staticmethod
    def _build_mislead_map(rows: Sequence[InformationReleaseRow]) -> List[MisleadOverturnRow]:
        out: List[MisleadOverturnRow] = []
        for row in rows:
            if not row.mislead_basis and not row.overturn_basis:
                continue
            out.append(
                MisleadOverturnRow(
                    kip_id=row.kip_id,
                    mislead_basis=row.mislead_basis,
                    overturn_basis=row.overturn_basis,
                )
            )
        return out
