"""
Model-first emotion rhythm designer for Step 7.
"""

from __future__ import annotations

import json
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import EmotionTemperatureCurvePlan, SceneEmotionTemperatureRow
from .utils import clean_text, parse_json_object, unique_keep_order


class EmotionRhythmDesigner:
    """Use LLM to design breathing structure and emotional rhythm."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("emotion_rhythm_designer")

    def design(
        self,
        *,
        rows: Sequence[SceneEmotionTemperatureRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Optional[EmotionTemperatureCurvePlan]:
        if not rows:
            return None

        system_prompt = self._prompt_manager.get("emotion_rhythm_designer")
        scene_ids = [clean_text(r.scene_id) for r in rows if clean_text(r.scene_id)]
        user_prompt = (
            "情绪温度输入（按场景顺序）：\n"
            "本轮目标：让观众在高压-缓冲-再升压中保持感受能力，而不是连续轰炸后的麻木。\n"
            "本轮硬约束（必须满足）：\n"
            "1) 若存在连续高温段，numb_segment_notes 必须给出带场景落点的修复动作，不能只写风险描述。\n"
            "2) 至少给出一个可执行的抗麻木动作，建议格式：Sx->Sy：加入___，让观众从___转为___。\n"
            "3) opening_emotion / ending_emotion / echo_note / rhythm_explanation 不能为空字符串。\n"
            "4) reversal_points 至少2个，且都必须来自输入 scene_id；empathy_peak_scene 也必须来自输入 scene_id。\n"
            "5) rhythm_explanation 必须写清高压-缓冲-再升压的场景顺序。\n"
            "6) cold_burst_scenes 至少1个，且至少有1个在 empathy_peak_scene 之前。\n"
            "7) numb_segment_notes 首行必须写：麻木风险判定：通过/不通过；依据：...\n"
            "8) 输出前先自行检查并回改不合格项，再输出最终 JSON。\n"
            f"可用 scene_id：{json.dumps(scene_ids, ensure_ascii=False)}\n"
            f"{json.dumps([r.model_dump(mode='json') for r in rows], ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮修改建议：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return None

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("curve_plan"), rows)

    def _parse(
        self,
        raw_plan: object,
        rows: Sequence[SceneEmotionTemperatureRow],
    ) -> Optional[EmotionTemperatureCurvePlan]:
        if not isinstance(raw_plan, dict):
            return None

        scene_ids = [clean_text(r.scene_id) for r in rows if clean_text(r.scene_id)]
        scene_set = set(scene_ids)

        def valid_scene_list(key: str) -> List[str]:
            raw = raw_plan.get(key)
            if not isinstance(raw, list):
                return []
            out: List[str] = []
            for item in raw:
                sid = clean_text(str(item))
                if sid in scene_set:
                    out.append(sid)
            return unique_keep_order(out)

        opening = clean_text(str(raw_plan.get("opening_emotion", "")))
        ending = clean_text(str(raw_plan.get("ending_emotion", "")))
        echo_note = clean_text(str(raw_plan.get("echo_note", "")))
        reversal_points = valid_scene_list("reversal_points")
        empathy_peak = clean_text(str(raw_plan.get("empathy_peak_scene", "")))
        cold_burst = valid_scene_list("cold_burst_scenes")
        rhythm_explanation = clean_text(str(raw_plan.get("rhythm_explanation", "")))

        raw_numb_notes = raw_plan.get("numb_segment_notes")
        numb_notes: List[str] = []
        if isinstance(raw_numb_notes, list):
            numb_notes = [clean_text(str(x)) for x in raw_numb_notes if clean_text(str(x))]
        numb_notes = unique_keep_order(numb_notes)

        if empathy_peak not in scene_set:
            return None
        if not opening or not ending or not echo_note:
            return None
        if not rhythm_explanation:
            return None

        return EmotionTemperatureCurvePlan(
            opening_emotion=opening,
            ending_emotion=ending,
            echo_note=echo_note,
            reversal_points=reversal_points,
            empathy_peak_scene=empathy_peak,
            cold_burst_scenes=cold_burst,
            numb_segment_notes=numb_notes,
            rhythm_explanation=rhythm_explanation,
        )
