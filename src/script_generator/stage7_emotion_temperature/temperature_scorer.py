"""
Model-first emotion temperature scorer for Step 7.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import AudienceEmotionDirection, SceneEmotionTemperatureRow
from .utils import clean_text, parse_enum, parse_json_object


class SceneEmotionTemperatureScorer:
    """Use LLM to score audience emotion temperature per scene."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("emotion_temperature_scorer")

    def score(
        self,
        scene_payloads: Sequence[dict],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneEmotionTemperatureRow]:
        if not scene_payloads:
            return []

        system_prompt = self._prompt_manager.get("emotion_temperature_scorer")
        user_prompt = (
            "场景输入（按主链顺序）：\n"
            "本轮目标：保全观众敏感度，避免看懂但无感，并为终局峰值建立温差与方向差。\n"
            "本轮硬约束（必须满足）：\n"
            "1) 不得出现连续3场 emotion_temperature>=4 且 is_buffer=false 且 release_degree<=1。\n"
            "2) 高温连续段（emotion_temperature>=4）至少每2场要出现一次释放/转向：is_buffer=true 或 release_degree>=2 或 emotion_direction改变。\n"
            "3) 任意连续3场 emotion_direction 不能全同，emotion_target 不能全同。\n"
            "4) 必须在中段（约30%-70%位置）至少放置1行：is_buffer=true 且 emotion_temperature<=3 且 release_degree>=2。\n"
            "5) emotion_temperature=5 的峰值场必须晚于这条中段缓冲行。\n"
            "6) 峰值前1-2场必须出现“对比动作证据”（降温/转向/目标切换至少一项），并写入 rationale。\n"
            "7) 输出前先自行检查并回改不合格行，再输出最终 JSON。\n"
            f"{json.dumps(list(scene_payloads), ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮修改建议：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return []

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("rows"), scene_payloads)

    def _parse(self, raw_rows: object, scene_payloads: Sequence[dict]) -> List[SceneEmotionTemperatureRow]:
        if not isinstance(raw_rows, list):
            return []

        scene_order = [clean_text(str(x.get("scene_id", ""))) for x in scene_payloads if clean_text(str(x.get("scene_id", "")))]
        scene_set = set(scene_order)
        intensity_map: Dict[str, int] = {}
        for item in scene_payloads:
            sid = clean_text(str(item.get("scene_id", "")))
            if not sid:
                continue
            try:
                level = int(item.get("intensity_level", 3))
            except Exception:
                level = 3
            intensity_map[sid] = max(1, min(5, level))

        out_map: Dict[str, SceneEmotionTemperatureRow] = {}
        for item in raw_rows:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_set or sid in out_map:
                continue

            direction = parse_enum(AudienceEmotionDirection, item.get("emotion_direction"))
            target = clean_text(str(item.get("emotion_target", "")))
            question = clean_text(str(item.get("audience_expectation_question", "")))
            rationale = clean_text(str(item.get("rationale", "")))

            try:
                temp = int(item.get("emotion_temperature", 3))
            except Exception:
                temp = 3
            temp = max(1, min(5, temp))

            try:
                release_degree = int(item.get("release_degree", 2))
            except Exception:
                release_degree = 2
            release_degree = max(0, min(5, release_degree))

            has_reversal = self._parse_bool(item.get("has_reversal"))
            is_buffer = self._parse_bool(item.get("is_buffer"))
            has_misalignment = self._parse_bool(item.get("has_emotion_misalignment"))

            if not direction:
                continue
            if not target:
                continue
            if not question:
                continue
            if not rationale:
                continue

            out_map[sid] = SceneEmotionTemperatureRow(
                scene_id=sid,
                intensity_level=intensity_map.get(sid, 3),
                emotion_temperature=temp,
                emotion_direction=direction,
                emotion_target=target,
                has_reversal=has_reversal,
                is_buffer=is_buffer,
                release_degree=release_degree,
                audience_expectation_question=question,
                has_emotion_misalignment=has_misalignment,
                rationale=rationale,
            )

        if any(sid not in out_map for sid in scene_order):
            return []
        return [out_map[sid] for sid in scene_order]

    @staticmethod
    def _parse_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        text = clean_text(str(value)).lower()
        if text in ("true", "1", "yes", "y", "是"):
            return True
        if text in ("false", "0", "no", "n", "否"):
            return False
        return False
