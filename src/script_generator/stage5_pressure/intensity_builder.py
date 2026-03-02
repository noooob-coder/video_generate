"""
Step 5 (1-2): build scene-level intensity scores and curve basis.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ...models import SceneIntensityScore, SceneMatrixRow
from .intensity_scorer import SceneIntensityScorer
from .utils import clean_text, scene_id_key, unique_keep_order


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
        return rows
