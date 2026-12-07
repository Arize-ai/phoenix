---
"@arizeai/phoenix-client": patch
---

Reject a `concurrency` that is not a positive integer in `runExperiment`, `evaluateExperiment`, `resumeExperiment` and `resumeEvaluation`. A value of `0`, a negative number or `NaN` started no workers, so the call hung or finished without running anything.
