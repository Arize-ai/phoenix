---
"@arizeai/phoenix-client": patch
---

Fix experiments treating a label-list classification evaluator (such as `createLanguageDetectionEvaluator`) as a criteria evaluator. Its `choices` is an array of string labels, which the criteria guard matched on `Array.isArray` alone, producing `undefined` evaluation names and throwing `criterionResults.map is not a function` on every run. The guard now requires the array items to be criterion objects.
