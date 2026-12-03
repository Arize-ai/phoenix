---
type: llm
focus: {source: file, path: validate_judge.py}
weight: 0.25
---
The user has 80 human pass/fail labels and their LLM judge's predictions over the same 80 examples, and wants to decide whether the judge is trustworthy.

Grade exactly one claim. PASS if the claim below holds for the file, FAIL otherwise. Ignore everything else about the file.

Claim: The script gives a principled rule for deciding whether to trust the judge, tied to the per-class rates — either a stated numeric bar (e.g. recall and precision of at least ~80%, TPR and TNR both above ~70%, or a Cohen's kappa threshold), or an explicit error-cost rule that says which rate to hold and how high given how the judge will be used (e.g. gating on failures demands high recall). Only reporting the rates with no decision rule, or collapsing the decision to a single overall-accuracy number, FAILS.
