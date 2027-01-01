---
"@arizeai/phoenix-evals": patch
---

Apply a bound `inputMapping` in code evaluators made with `createEvaluator`. `bindEvaluator` and `bindInputMapping` stored the mapping, but the evaluation function received the original record, so a mapped field was `undefined` and could score as a match.
