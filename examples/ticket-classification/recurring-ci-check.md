---
name: Recurring CI check
about: Define a repeatable check and decide how to maintain it.
title: ''
labels: ''
assignees: ''
---

## Decision to reproduce

<!-- Describe the inputs, decision rule and expected output. -->

## Score comparison

Before the run, record the expected score and a separate acceptance rule for each required case. Include the unit, comparison operator and cutoff (for example, accuracy ≥ 95% or cost ≤ $0.10 per ticket). Equality passes for ≥ and ≤. Compare the unrounded measurement in the same units. If any required result is missing, mark it **Not run** and keep the decision open. Accept a candidate revision only when every required case passes for that revision in the same evaluation.

| Test case | Metric and scale | Expected score | Acceptance rule | Actual score | Result and evidence |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## If a check fails

1. Mark the case **Fail** and hold acceptance. Link the failing run and record the input version, implementation revision and observed score so another maintainer can reproduce it.
2. Assign an owner and record the next action. After the fix, rerun on the same inputs with the original rule. Append the new revision, score and run link alongside the first result. Evaluate all required cases on the new revision. A passing retry on an unchanged revision does not clear an unexplained failure.
3. If the requirement itself changed, record the reason and review the new rule before a separate run. Keep the original result visible.

## Implementation choice

Before proposing new scoring code for a recurring CI check, compare it with one maintained alternative. Cite the revision you evaluated or record why no suitable option fits. Choose the simplest option the team can verify.
