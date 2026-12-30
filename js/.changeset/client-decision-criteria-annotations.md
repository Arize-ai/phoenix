---
"@arizeai/phoenix-client": patch
---

Keep per-criterion annotations and the `DECISION` kind for decision-model evaluators in experiments. The helpers that recognise phoenix-evals evaluators assumed `kind === "LLM"`, so a `ClassificationEvaluator` backed by a decision model (which now reports `kind: "DECISION"`) was not recognised: a multi-criteria evaluator collapsed to a single annotation holding only the last criterion's answer, and the annotation was mislabelled. The criteria guard and the phoenix-evals LLM-evaluator guard now accept both `"LLM"` and `"DECISION"`, and the adapted evaluator carries the evaluator's own kind instead of hardcoding `"LLM"`, so each criterion is recorded under its own name with the correct annotator kind.
