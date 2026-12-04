---
"@arizeai/phoenix-evals": minor
---

Classify multiple criteria in one request. `createClassificationEvaluator` now also accepts a list of criteria as `choices`, each with a `name`, an `instruction`, `labels` mapped to optional descriptions, an optional `scoreMap` and an optional `optimizationDirection`. It returns a `CriteriaClassificationEvaluator` whose `evaluate` resolves to one `CriterionResult` per criterion. Labels stay constrained to each criterion's labels in the structured-output schema, and a criterion that fails (an unknown label, a missing answer or a decision-model refusal) carries a `failure`, its reason as the explanation and `failure_kind` in the metadata, without discarding the other criteria. `generateClassifications` is the multi-criterion counterpart of `generateClassification`.
