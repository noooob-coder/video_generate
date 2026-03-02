"""
Step 5 (1-2): build scene-level intensity scores and curve basis.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

from ...models import SceneIntensityScore, SceneMatrixRow
from .intensity_scorer import SceneIntensityScorer
from .utils import clean_text, contains_any, scene_id_key, unique_keep_order


class PressureCurveBuilder:
    def __init__(self, scorer: Optional[SceneIntensityScorer] = None):
        self._scorer = scorer or SceneIntensityScorer()

    def build(
        self,
        *,
        main_chain: Sequence[str],
        scenes: Sequence[SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneIntensityScore]:
        scene_map: Dict[str, SceneMatrixRow] = {clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)}
        chain = [clean_text(sid) for sid in main_chain if clean_text(sid) in scene_map]
        if len(chain) < 2:
            chain = sorted(list(scene_map.keys()), key=scene_id_key)
        if not chain:
            return []

        model_rows = self._build_with_model(chain=chain, scene_map=scene_map, revision_notes=revision_notes)
        if model_rows:
            return model_rows

        return self._build_with_rules(chain=chain, scene_map=scene_map, revision_notes=revision_notes)

    def _build_with_model(
        self,
        *,
        chain: Sequence[str],
        scene_map: Dict[str, SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneIntensityScore]:
        payloads = []
        for idx, scene_id in enumerate(chain, start=1):
            scene = scene_map[scene_id]
            payloads.append(
                {
                    "order": idx,
                    "scene_id": scene_id,
                    "conflict_axis": clean_text(scene.conflict_axis),
                    "time_pressure_text": clean_text(scene.time_pressure),
                    "scene_goal": clean_text(scene.scene_goal),
                    "cost_a": clean_text(scene.cost_a),
                    "cost_b": clean_text(scene.cost_b),
                    "power_shift": clean_text(scene.power_shift),
                    "info_rearrangement": clean_text(scene.info_rearrangement),
                    "escalation_level": int(scene.escalation_level),
                    "participants": list(scene.participants or []),
                }
            )
        scored = self._scorer.score(payloads, revision_notes=revision_notes)
        if not scored:
            return []

        rows: List[SceneIntensityScore] = []
        previous = None
        for scene_id in chain:
            item = scored.get(scene_id)
            if not item:
                return []

            risk = int(item["risk_level"])
            irr = int(item["irreversibility"])
            tm = int(item["time_pressure"])
            imp = int(item["impact_scope"])
            raw_score = risk + irr + tm + imp
            combined = int(item.get("combined_score", 0))
            if combined <= 0:
                combined = raw_score
            delta = 0 if previous is None else combined - previous
            previous = combined

            rows.append(
                SceneIntensityScore(
                    scene_id=scene_id,
                    risk_level=risk,
                    irreversibility=irr,
                    time_pressure=tm,
                    impact_scope=imp,
                    raw_score=raw_score,
                    combined_score=combined,
                    delta_from_previous=delta,
                    amplifiers_applied=unique_keep_order(item.get("amplifiers_applied", [])),
                    rationale=clean_text(str(item.get("rationale", ""))) or "模型未给出明确理由。",
                )
            )

        return self._normalize_curve(rows, revision_notes=revision_notes)

    def _build_with_rules(
        self,
        *,
        chain: Sequence[str],
        scene_map: Dict[str, SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneIntensityScore]:
        rows: List[SceneIntensityScore] = []
        previous = None
        max_so_far = 0
        note_blob = " ".join([clean_text(str(x)) for x in (revision_notes or [])])
        smooth_required = contains_any(note_blob, ["中段", "塌陷", "递增", "退路收缩", "强度曲线"])

        for idx, scene_id in enumerate(chain):
            scene = scene_map[scene_id]
            risk = self._score_risk(scene)
            irreversibility = self._score_irreversibility(scene)
            time_pressure = self._score_time_pressure(scene.time_pressure)
            impact_scope = self._score_impact_scope(scene)
            raw_score = risk + irreversibility + time_pressure + impact_scope
            combined = raw_score
            amplifiers: List[str] = []

            if previous is not None and combined < previous - 2:
                combined = previous - 1
                amplifiers.append("时间压缩")

            if smooth_required and previous is not None and combined < previous - 1:
                combined = previous - 1
                amplifiers.append("扩大波及范围")

            if idx >= max(1, len(chain) - 2) and combined <= max_so_far:
                combined = max_so_far + 1
                amplifiers.append("不可逆机制")

            delta = 0 if previous is None else combined - previous
            rationale = (
                f"风险{risk}/不可逆{irreversibility}/时压{time_pressure}/波及{impact_scope}，"
                f"原始{raw_score}，综合{combined}。"
            )
            rows.append(
                SceneIntensityScore(
                    scene_id=scene_id,
                    risk_level=risk,
                    irreversibility=irreversibility,
                    time_pressure=time_pressure,
                    impact_scope=impact_scope,
                    raw_score=raw_score,
                    combined_score=combined,
                    delta_from_previous=delta,
                    amplifiers_applied=unique_keep_order(amplifiers),
                    rationale=rationale,
                )
            )
            previous = combined
            max_so_far = max(max_so_far, combined)

        return self._normalize_curve(rows, revision_notes=revision_notes if smooth_required else None)

    @staticmethod
    def _score_risk(scene: SceneMatrixRow) -> int:
        blob = " ".join(
            [
                clean_text(scene.scene_goal),
                clean_text(scene.cost_a),
                clean_text(scene.cost_b),
                clean_text(scene.power_shift),
                clean_text(scene.info_rearrangement),
            ]
        )
        if contains_any(blob, ["死亡", "致命", "崩塌", "毁灭", "灭亡", "自杀"]):
            return 5
        if contains_any(blob, ["开除", "名誉", "曝光", "停职", "起诉", "审判", "封杀", "撤职"]):
            return 4
        if contains_any(blob, ["资金", "合同", "资产", "证据", "账户", "断供", "赔偿"]):
            return 3
        if contains_any(blob, ["决裂", "背叛", "离婚", "分手", "断绝来往"]):
            return 2
        return max(1, min(5, int(scene.escalation_level)))

    @staticmethod
    def _score_irreversibility(scene: SceneMatrixRow) -> int:
        blob = " ".join(
            [
                clean_text(scene.scene_goal),
                clean_text(scene.time_pressure),
                clean_text(scene.power_shift),
                clean_text(scene.info_rearrangement),
                clean_text(scene.cost_a),
                clean_text(scene.cost_b),
            ]
        )
        base = max(1, min(5, int(scene.escalation_level) - 1 if int(scene.escalation_level) > 1 else 1))
        if contains_any(blob, ["死亡", "开庭", "立案", "公开", "媒体", "冻结", "封禁", "不可撤回"]):
            return max(base, 5)
        if contains_any(blob, ["起诉", "审查", "纪律", "警方", "董事会", "公示", "辞职", "退学"]):
            return max(base, 4)
        if contains_any(blob, ["撕毁", "决裂", "断供", "封存"]):
            return max(base, 3)
        return base

    @staticmethod
    def _score_time_pressure(text: str) -> int:
        text = clean_text(text)
        if not text:
            return 1
        if contains_any(text, ["当场", "立刻", "马上", "立即", "现在", "此刻"]):
            return 5
        if contains_any(text, ["今晚", "明天", "24小时", "倒计时", "最后期限", "截止前"]):
            return 4
        if re.search(r"\d+\s*(分钟|小时|天|周)", text):
            return 3
        if contains_any(text, ["期限", "开庭", "审查", "本周", "今日", "窗口期"]):
            return 3
        return 2

    @staticmethod
    def _score_impact_scope(scene: SceneMatrixRow) -> int:
        blob = " ".join(
            [
                clean_text(scene.scene_goal),
                clean_text(scene.power_shift),
                clean_text(scene.info_rearrangement),
                clean_text(scene.conflict_axis),
            ]
        )
        if contains_any(blob, ["社会", "系统", "公众", "舆论", "全网", "行业", "城市", "国家"]):
            return 5
        if contains_any(blob, ["公司", "组织", "法院", "警方", "董事会", "机构", "平台", "学校", "医院"]):
            return 4
        if contains_any(blob, ["家庭", "家人", "孩子", "配偶", "父母", "兄弟姐妹"]):
            return 3
        if len(scene.participants) >= 2:
            return 2
        return 1

    @staticmethod
    def _smooth_curve(rows: List[SceneIntensityScore]) -> None:
        if len(rows) < 3:
            return
        for idx in range(1, len(rows)):
            prev = rows[idx - 1]
            cur = rows[idx]
            if cur.combined_score < prev.combined_score - 1:
                cur.combined_score = prev.combined_score - 1
                cur.delta_from_previous = cur.combined_score - prev.combined_score
                amps = list(cur.amplifiers_applied)
                amps.append("时间压缩")
                cur.amplifiers_applied = unique_keep_order(amps)
        rows[0].delta_from_previous = 0

    def _normalize_curve(
        self,
        rows: List[SceneIntensityScore],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneIntensityScore]:
        if not rows:
            return rows
        note_blob = " ".join([clean_text(str(x)) for x in (revision_notes or [])])
        smooth_required = contains_any(note_blob, ["中段", "塌陷", "递增", "退路收缩", "强度曲线"])
        if smooth_required:
            self._smooth_curve(rows)
        if len(rows) >= 2 and rows[-1].combined_score <= rows[0].combined_score:
            rows[-1].combined_score = rows[0].combined_score + 1
            rows[-1].delta_from_previous = rows[-1].combined_score - rows[-2].combined_score
            amps = list(rows[-1].amplifiers_applied)
            amps.append("不可逆机制")
            rows[-1].amplifiers_applied = unique_keep_order(amps)
        return rows
