"""
Model-first rhythm planner for Step 5.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import AmplifierUsageEntry, EmotionTemperatureEntry, PressureRhythmPlan
from .utils import clean_text, parse_json_object, unique_keep_order


class PressureRhythmPlanner:
    """Use LLM to produce rhythm plan + advanced outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("pressure_rhythm_planner")

    def plan(
        self,
        *,
        scene_payloads: Sequence[dict],
        intensity_payloads: Sequence[dict],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[Optional[PressureRhythmPlan], List[AmplifierUsageEntry], List[EmotionTemperatureEntry]]:
        if not intensity_payloads:
            return None, [], []

        system_prompt = self._prompt_manager.get("pressure_rhythm_planner")
        user_prompt = (
            "场景信息：\n"
            f"{json.dumps(list(scene_payloads), ensure_ascii=False)}\n\n"
            "强度信息：\n"
            f"{json.dumps(list(intensity_payloads), ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮修改建议：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return None, [], []

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload, intensity_payloads)

    @staticmethod
    def _parse(payload: dict, intensity_payloads: Sequence[dict]) -> Tuple[Optional[PressureRhythmPlan], List[AmplifierUsageEntry], List[EmotionTemperatureEntry]]:
        if not isinstance(payload, dict):
            return None, [], []

        scene_ids = [clean_text(str(x.get("scene_id", ""))) for x in intensity_payloads if clean_text(str(x.get("scene_id", "")))]
        scene_set = set(scene_ids)

        raw_plan = payload.get("rhythm_plan")
        if not isinstance(raw_plan, dict):
            return None, [], []

        def valid_scene_list(key: str) -> List[str]:
            raw = raw_plan.get(key)
            if not isinstance(raw, list):
                return []
            out = []
            for item in raw:
                sid = clean_text(str(item))
                if sid in scene_set:
                    out.append(sid)
            return unique_keep_order(out)

        phase_one = valid_scene_list("phase_one_scenes")
        phase_two = valid_scene_list("phase_two_scenes")
        phase_three = valid_scene_list("phase_three_scenes")
        fake_climax = clean_text(str(raw_plan.get("fake_climax_scene", "")))
        true_climax = clean_text(str(raw_plan.get("true_climax_scene", "")))
        buffers = valid_scene_list("buffer_scenes")
        explanation = clean_text(str(raw_plan.get("explanation", "")))

        if fake_climax not in scene_set:
            fake_climax = ""
        if true_climax not in scene_set:
            true_climax = ""

        plan = PressureRhythmPlan(
            phase_one_scenes=phase_one,
            phase_two_scenes=phase_two,
            phase_three_scenes=phase_three,
            fake_climax_scene=fake_climax,
            true_climax_scene=true_climax,
            buffer_scenes=buffers,
            explanation=explanation,
        )

        amp_map: Dict[str, AmplifierUsageEntry] = {}
        raw_amp = payload.get("amplifier_log")
        if isinstance(raw_amp, list):
            for item in raw_amp:
                if not isinstance(item, dict):
                    continue
                sid = clean_text(str(item.get("scene_id", "")))
                if sid not in scene_set:
                    continue
                amps = []
                if isinstance(item.get("amplifiers"), list):
                    amps = [clean_text(str(x)) for x in item.get("amplifiers") if clean_text(str(x))]
                amp_map[sid] = AmplifierUsageEntry(
                    scene_id=sid,
                    amplifiers=unique_keep_order(amps),
                    evidence=clean_text(str(item.get("evidence", ""))),
                )

        emo_map: Dict[str, EmotionTemperatureEntry] = {}
        raw_emo = payload.get("emotion_map")
        if isinstance(raw_emo, list):
            for item in raw_emo:
                if not isinstance(item, dict):
                    continue
                sid = clean_text(str(item.get("scene_id", "")))
                if sid not in scene_set:
                    continue
                try:
                    temp = int(item.get("temperature", 3))
                except Exception:
                    temp = 3
                temp = max(1, min(5, temp))
                emo_map[sid] = EmotionTemperatureEntry(
                    scene_id=sid,
                    temperature=temp,
                    state=clean_text(str(item.get("state", ""))) or "紧绷",
                    function=clean_text(str(item.get("function", ""))) or "升压推进",
                    reason=clean_text(str(item.get("reason", ""))) or "模型未提供原因，使用默认说明。",
                )

        amplifier_log: List[AmplifierUsageEntry] = []
        emotion_map: List[EmotionTemperatureEntry] = []
        for sid in scene_ids:
            amp = amp_map.get(sid)
            if not amp:
                amp = AmplifierUsageEntry(scene_id=sid, amplifiers=["无显式放大器"], evidence="模型未返回该场，使用默认。")
            if not amp.amplifiers:
                amp.amplifiers = ["无显式放大器"]
            amplifier_log.append(amp)

            emo = emo_map.get(sid)
            if not emo:
                emo = EmotionTemperatureEntry(
                    scene_id=sid,
                    temperature=3,
                    state="紧绷",
                    function="压力整理",
                    reason="模型未返回该场，使用默认。",
                )
            emotion_map.append(emo)

        return plan, amplifier_log, emotion_map
