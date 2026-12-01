---
"@arizeai/phoenix-client": minor
---

`runExperiment`, `evaluateExperiment` and `resumeEvaluation` accept a phoenix-evals criteria classification evaluator and record one evaluation per criterion, named after the criterion. A criterion that could not be classified is recorded with no score or label, its reason as the explanation and `failure_kind` in the metadata, matching phoenix-evals for Python. `resumeEvaluation` re-runs the evaluator when any of its criteria's evaluations is missing or errored.
