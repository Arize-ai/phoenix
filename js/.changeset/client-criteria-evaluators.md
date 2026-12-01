---
"@arizeai/phoenix-client": minor
---

`runExperiment`, `evaluateExperiment` and `resumeEvaluation` accept a phoenix-evals criteria classification evaluator and record one evaluation per criterion, named after the criterion. A criterion that failed is recorded as an errored evaluation, and `resumeEvaluation` re-runs the evaluator when any of its criteria is missing or failed.
