---
"@arizeai/phoenix-client": patch
---

An `average` acceptance criterion whose mean equals the threshold now passes despite floating-point rounding (e.g. `(0.7 + 0.1) / 2` against a threshold of `0.4`).
