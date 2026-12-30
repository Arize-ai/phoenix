---
"@arizeai/phoenix-client": patch
---

Document on `createEvaluator` and `updateEvaluator` that an LLM evaluator's prompt version must define a function tool for each output config, and that Phoenix server 23.5.0 or later refuses a prompt version that breaks this with 422 `invalid_argument`.
