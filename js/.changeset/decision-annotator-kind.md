---
"@arizeai/phoenix-evals": minor
---

Report decision-model classifications with the `DECISION` evaluation kind. A `ClassificationEvaluator` backed by a decision model (`isDecisionModel`) previously inherited `kind: "LLM"`, so its annotations logged to Phoenix as `annotatorKind: "LLM"`, indistinguishable from an LLM judge. The kind is now derived from the judge type at construction — `"DECISION"` for a decision model, `"LLM"` otherwise — and `EvaluationKind` gains the `"DECISION"` member. This requires a Phoenix server that supports the `DECISION` annotator kind.
