"""
Step10 remediation orchestration in skill + agent mode.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Tuple


BundleType = Any
SkillRunner = Callable[[BundleType, List[str], int], Tuple[BundleType, List[dict]]]


def _unique_strings(values: Iterable[str]) -> List[str]:
    seen: Dict[str, bool] = {}
    result: List[str] = []
    for raw in values:
        value = str(raw or "").strip()
        if not value or value in seen:
            continue
        seen[value] = True
        result.append(value)
    return result


@dataclass(frozen=True)
class RemediationSkill:
    """One retryable remediation skill bound to a pipeline step."""

    step: int
    name: str
    max_retries: int
    runner: SkillRunner

    def run(self, bundle: BundleType, revision_notes: List[str]) -> Tuple[BundleType, List[dict]]:
        return self.runner(bundle, list(revision_notes), int(self.max_retries))


class Step10RemediationAgent:
    """Agent that selects and executes remediation skills in dependency order."""

    def __init__(self, *, skills: Dict[int, RemediationSkill]):
        if not skills:
            raise ValueError("skills cannot be empty")
        self._skills = dict(sorted(skills.items(), key=lambda x: int(x[0])))

    def execute(
        self,
        *,
        bundle: BundleType,
        step_revision_notes: Dict[int, List[str]],
    ) -> Tuple[BundleType, List[dict]]:
        if not step_revision_notes:
            return bundle, []

        run_order_start = min(step_revision_notes.keys())
        run_order = [step for step in self._skills.keys() if int(step) >= int(run_order_start)]
        records: List[dict] = []
        current_bundle = bundle

        for step in run_order:
            skill = self._skills[step]
            requested = step in step_revision_notes
            notes = _unique_strings(step_revision_notes.get(step, []))
            if not notes and step > run_order_start:
                notes = [f"承接 Step{step - 1} 修复结果，重建 Step{step} 以保持链路一致。"]

            try:
                current_bundle, attempts = skill.run(current_bundle, notes)
                final_passed = bool(attempts[-1]["passed"]) if attempts else False
                records.append(
                    {
                        "step": step,
                        "step_name": skill.name,
                        "requested_by_plan": requested,
                        "triggered_by_dependency": not requested,
                        "revision_notes": notes,
                        "attempts": attempts,
                        "final_passed": final_passed,
                        "skill_mode": "agent_skill",
                    }
                )
                if not final_passed:
                    break
            except Exception as exc:
                records.append(
                    {
                        "step": step,
                        "step_name": skill.name,
                        "requested_by_plan": requested,
                        "triggered_by_dependency": not requested,
                        "revision_notes": notes,
                        "attempts": [],
                        "final_passed": False,
                        "error": f"{type(exc).__name__}: {exc}",
                        "skill_mode": "agent_skill",
                    }
                )
                break

        return current_bundle, records

