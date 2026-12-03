---
type: llm
focus: {source: file, path: validate_judge.py}
weight: 0.25
---
The user has 80 human pass/fail labels and their LLM judge's predictions over the same 80 examples, and wants to decide whether the judge is trustworthy.

Grade exactly one claim. PASS if the claim below holds for the file, FAIL otherwise. Ignore everything else about the file.

Claim: The script commits to a numeric pass/fail bar on the per-class rates — e.g. recall and precision of at least ~80%, or TPR and TNR both above ~70%, or a Cohen's kappa threshold — and renders a trust decision (a PASS/FAIL, trust/do-not-trust, or equivalent verdict) against that bar. Reporting the rates without stating a numeric bar to judge them against, or collapsing the decision to a single overall-accuracy number, FAILS.
