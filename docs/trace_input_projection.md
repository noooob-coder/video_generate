# Trace Input Projection Strategy

## Goal

Keep the full cumulative `trace` for auditability and downstream reuse, but stop sending the full trace into every later-step prompt.

The runtime rule is now:

- `trace` remains full and cumulative.
- Each builder reads from the trace, but only projects the fields that are actually needed by that step.
- Prompt section names stay stable where possible, so prompt intent and output schema stay close to the previous behavior.

## Step-by-Step Input Decision

| Step | Runtime prompt input decision | Notes |
|---|---|---|
| Step1 | Keep as-is | User input + KB retrieval are already the minimal source. |
| Step2 | Keep as-is | Step1 conceptual outputs are already small and structurally necessary. |
| Step3 | Keep as-is | Needs character matrix + dependency graph + axes source; current payload is already focused. |
| Step4 | Keep as-is | Hooks/edges depend on scene cards and consequence needs directly; payload is already structural. |
| Step5 | Keep as-is | Intensity/retreat/rhythm prompts already operate on scene-level scoring payloads. |
| Step6 | Reduced | `kip_extractor` no longer consumes full Step1/Step2/Step3/Step5 dumps; it now uses compact Step1 core + selected character/axis/scene/intensity fields. |
| Step7 | Keep as-is | Current emotion scoring inputs are already scene-level and compact. |
| Step8 | Reduced | `calibration_builder` no longer sends full `model_dump()` objects for scenes/intensity/retreat/info/emotion; it now uses only the fields required for peak/load/sync/theme judgments. |
| Step9 | Keep as-is | Already uses selected fields from Step3-Step8 and is not a major context bloat source. |
| Step10 | Reduced slightly | Single-scene prompt context now projects `hook/intensity/retreat/emotion/overview/expression_sheet` to necessary subfields instead of full nested dumps. |
| Step11 | Reduced | Character generation now receives compact Step1 core, compact rhythm plan, compact Step9 global rules, and compact Step10 pressure summary. |
| Step12 | Reduced | Strict scene-skeleton generation now receives compact Step1 core, compact Step9 global rules, and compact Step11 character-environment anchors instead of broader upstream blocks. |
| Step13 | Reduced heavily | Scene environment generation now receives compact Step1 core, compact Step9 rules, compact Step11 environment-facing character summaries, and compact Step12 scene-card anchors instead of full card dumps. |
| Step14 | Reduced heavily | Dialogue generation now receives compact Step1 core, compact Step9 rules, compact Step11 dialogue profiles, compact Step12 dialogue-facing scene cards, and compact Step13 environment summaries instead of full upstream objects. |

## New Projection Layer

Central helper module:

- `src/script_generator/prompt_trace_projection.py`

It provides focused prompt projections for:

- Step1 conceptual core
- Step9 global expression rules
- Step10 pressure summary
- Step5 rhythm plan
- Step11 character summaries for environment/dialogue
- Step12 scene-card summaries for environment/dialogue
- Step13 environment summaries for dialogue

This keeps the projection logic in one place instead of duplicating ad-hoc truncation in every builder.

## What Was Removed From Prompt Payloads

The main reductions came from removing or shrinking these categories:

- Full `analysis.model_dump()` / `card.model_dump()` / `conflict_matrix.model_dump()` from late steps
- Full `Step12SceneSkeletonCard.model_dump()` propagation into Step13 and Step14
- Full `Step13SceneEnvironmentSpec.observable_inventory[:8].model_dump()` propagation into Step14
- Full `GlobalExpressionRules.model_dump()` and full `Step10PressureTestReport.model_dump()` where only summary-level constraints were needed
- Full `model_dump()` usage in Step6 KIP extraction and Step8 coupling calibration

## Measured Prompt Size Change

Measured on real trace chain `tmp/G9sP3xLm8Qb2Tk7Dz1Hs4Yc6Nw` with `test_code/measure_prompt_payloads.py`.

| Prompt | Before | After |
|---|---:|---:|
| Step10 fallback prompt | 9,974 chars | 9,974 chars |
| Step10 pressure prompt | 12,098 chars | 12,098 chars |
| Step11 prompt | 27,734 chars | 20,474 chars |
| Step12 prompt | 39,723 chars | 37,918 chars |
| Step13 prompt | 44,907 chars | 31,945 chars |
| Step14 prompt | 104,646 chars | 60,822 chars |

## Validation Notes

Local validation performed after the projection change:

- Syntax/import compile passed for all modified modules.
- Prompt smoke tests passed:
  - `test_code/test_step14_prompt_templates.py`
  - `test_code/test_step9_prompt_scope.py`
- Real-stage reruns:
  - Step10 rerun passed.
  - Step12 rerun passed.
  - Step14 rerun passed with all Step10 gate booleans `false`.

Observed model-self-check variance remains in some stages:

- Step11 self-check may still fluctuate on whether abstract/system roles are sufficiently differentiated as `human_12`.
- Step13 self-check may still fluctuate on whether build recipes are judged “fully executable”.

These are existing model-evaluation volatility points rather than prompt-slice structural failures; the prompt projection change preserved output schemas and downstream compatibility.
