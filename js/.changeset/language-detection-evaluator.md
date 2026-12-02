---
"@arizeai/phoenix-evals": minor
---

Add a built-in language detection evaluator (createLanguageDetectionEvaluator) that classifies the primary natural language of a conversation session into a fixed label set. `ClassificationEvaluator`'s `choices` may now be a plain list of labels (no score map), and a `ClassificationChoices` type is exported. The choices type is now carried through the evaluator's arguments, constructor, and return type, so `evaluator.choices` reflects the real shape of the choices passed in (a label list or a score map) rather than being asserted.
