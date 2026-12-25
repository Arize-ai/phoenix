---
"@arizeai/phoenix-evals": patch
---

Reject a non-finite `beta` in `computePrecisionRecallFScore` and the precision, recall and F-beta code evaluators. `beta: Infinity` passed the `> 0` check and the F-score came back as `NaN` under the metric name `fInfinity`. It now throws `beta must be finite and > 0`, matching the Python `PrecisionRecallFScore`.
