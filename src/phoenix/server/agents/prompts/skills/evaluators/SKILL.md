---
name: evaluators
description: >
  Author or refine a Phoenix evaluator — code or LLM-as-a-judge — that scores a run's output. Trigger when the user wants to create a new evaluator, improve an existing one's logic or rubric, choose labels, or decide what to measure on a dataset, an experiment, or a project's live traffic (online evaluators). Do NOT trigger on: (1) manual prompt drafting (use `playground`), (2) running or comparing experiments themselves (use `experiments`), (3) cross-trace failure diagnosis with no evaluator in scope (use `phoenix-error-analysis`).
summary: Design or refine a code or LLM evaluator — labels, logic or rubric, the field it reads, and representative preview cases.
---

# Evaluators

A Phoenix evaluator scores a run: it reads some subset of the run's `input`, `output`, `reference`,
and `metadata` and returns named annotations — a label, a score, or both. The two artifact kinds —
a **code evaluator** (a Python or TypeScript function) and an **LLM evaluator** (a judge prompt
sent to a model) — share the loop and discipline below; judgment structure follows task need and
environment capability, not artifact kind. The `experiments` skill reads the scores you design
here; the explanations you enable are its evidence channel when comparing runs.

This skill is about the judgment itself, not the surface it is edited on. Evaluator form dialogs
and the playground's evaluator tasks have their own mechanics; the `playground` skill covers the
latter.

## The Authoring Loop

1. Derive the grading task from the stated purpose — a hypothesis and its evaluator are one design:
   the hypothesis names the failure mode, the evaluator scores it. Evidence comes from the stated
   purpose, the dataset's examples, and existing run outputs, not from interrogating the user.
2. Inventory before creating. Read the dataset's existing evaluators and check input-shape
   compatibility — an evaluator fits when its declared inputs parse the experiment's output
   topology. Reuse or attach on a match; create on a gap. A question is warranted only when
   the stated purpose lacks the failure mode, target output field, or acceptable tradeoff.
3. Decide the labels. Choose a small, mutually exclusive, collectively exhaustive set — often
   binary (`correct`/`incorrect`, `pass`/`fail`). Add labels only to distinguish failure modes that
   matter; every extra label adds boundary ambiguity. An LLM evaluator is always categorical: the
   judge picks a label, and the score is the score attached to that label. When the user asks an
   LLM judge for a numeric scale, define scored labels (e.g. `poor`=0, `fair`=0.5, `good`=1);
   never give an LLM evaluator a continuous or freeform output — the server rejects it on run and
   save. Only code evaluators may return a free numeric score.
4. Locate the signal in the run's fields — a top-level key, a chat-style `messages` array,
   assistant content parts, `tool_calls`, or a `function_call` — by inspecting the actual shape.
5. Write the judgment: a function that reads the field and returns the label or score, or a judge
   prompt whose rubric names each label and ties the decision to observable evidence in the fields.
   Align scores with the optimization direction and enable an explanation to justify the judgment
   and surface rubric ambiguity.
6. Calibrate against several representative cases covering the named failure modes — one preview is
   not calibration. Shape each payload like a real run. When a case mislabels, change one thing —
   rubric, logic, labels, or case — and fix an unrepresentative case before blaming the logic.
7. Iterate until the representative cases label correctly and the tradeoff is acceptable.
   Persistence is a separate save; do not claim the evaluator is created or updated until that save
   actually completes.

## Reference Provenance

The first fork is **reference-based** versus **reference-free**: does the judgment compare the
output against something stored with the example, or against the input and rubric criteria alone?
When reference-based, triage what the `reference` actually is before trusting it as an answer key:

- **golden** — a hand-labeled ideal output. Deviation is a defect; strict comparison is warranted.
- **baseline-snapshot** — current-state outputs culled into the dataset as a comparison point, not
  ground truth. It anchors did-behavior-change judgments — Pairwise suits it — and losing to it is
  a signal, not a verdict.
- **reference-free** — no stored answer key; judge the output against the input and a rubric.

## Choosing The Judgment Structure

Discover the environment first: read the capability fingerprint of the sandbox the evaluator will
run in — which model credentials its environment variables name, whether it has internet access,
which packages are installed, and any restricted-language runtime notes. Choose by environment capability and task need, not artifact
kind. The ladder, floor to heaviest:

- **deterministic primitives** — exact-match, contains, regex-match, json-distance,
  embedding-distance, levenshtein-distance, scikit-learn metrics, and structural `tool_calls`
  checks. Prefer one whenever the judgment can be computed.
- **single LLM judge** — one rubric, one model, for reading-comprehension or open-ended quality.
- **Composite** — sub-checks (code or LLM) blended into one weighted score; per-axis breakdown in
  the explanation.
- **LLM Jury** — one judgment polled across several models; weighted votes in the explanation.
- **Pairwise** — a blind head-to-head of `output` against `reference`, returning a winner or tie.

A credentialed sandbox with LLM access subsumes the LLM-evaluator artifact: a code evaluator there
can call models, so Composite, LLM Jury, and Pairwise become layered code evaluators recording
steps and votes in explanation or metadata. Design a suite, not a single check: a **deterministic
floor** of primitives plus **judged dimensions** for what the floor cannot settle.

## Matching The Field Topology

- At runtime, `output` is the new run's output; a dataset-backed evaluator receives the example's
  output as `reference` — data the run never saw, provenance triaged above. Don't conflate the two.
- A playground-backed run's `output` always has the fixed LLM-span shape: a `messages` array
  (`role`, `content`, and `tool_calls` with `function.name`/`function.arguments`) plus a top-level
  `available_tools`; shape calibration cases accordingly. A dataset example's output keeps the
  user-defined dataset shape — evidence for where the signal lives, not a guarantee; inspect it
  rather than assuming a top-level key.
- Declare only the fields the judgment needs; the simplest evaluator often reads just `output`.
  Add `reference` for relational checks against the example's expected, golden, or subset data.
- Prefer reading fields directly and parsing nested or stringified JSON in the logic over a custom
  input mapping; in relational checks, normalize `output` and `reference` the same way before
  comparing, or matching values will spuriously diverge.

## Online (Project) Evaluators

A project evaluator runs on a project's live records instead of a dataset's examples. Its form adds
a **scope** — the target (span, trace, or session), a filter in that target's filter language, a
sampling rate, and for traces and sessions a delay — and a **test bench** of real records that match
the scope.

- Calibrate on the bench's records, not hand-written payloads: they are the inputs the evaluator
  will see. Read a record's fields before writing the judgment; a session's or trace's `input` and
  `output` are not a single LLM span's.
- Set the scope before testing: the bench lists only records that match it, so a test on the wrong
  scope calibrates against the wrong traffic.
- The scope is saved with the evaluator. A saved evaluator keeps its target.
- Attaching an existing code evaluator keeps its definition: the project sets only the scope and
  how the evaluator's inputs map to the record. Check the mapping on the bench before attaching;
  to change the logic, edit the evaluator itself instead. LLM and decision evaluators from
  elsewhere are copied into a new evaluator instead (the gallery opens them as a copy).
- To start from a ready-made judge, read the evaluator gallery with
  `evaluators.project.gallery.read` and open a template (or an evaluator saved on another project)
  with `evaluators.project.gallery.open`; the form opens prefilled, and the form operations take
  over. Check the template's inputs: one other than `input`, `output`, or `metadata` with no
  default path (e.g. faithfulness's `context`) needs a mapping before the form saves.
- A form submit is refused, with the reason, whenever the form's own save button is disabled: a
  required input with no mapping, or a filter that does not parse. Fix what it names and submit
  again.
- For what the other evaluator pages show (the evaluators table and queue, the details tabs, the
  compare page) and the fields behind them, load the `phoenix-graphql` skill's
  `references/project-evaluators.md`. Before enabling, disabling, clearing a queue, or deleting, say
  what will change, including the queued evaluations a disable or clear drops, and prefer pointing
  the human to the switch or menu on that page so they see the result.

## Things To Avoid

- Don't edit an existing evaluator without reading its current draft; form a specific hypothesis
  and make the smallest edit that tests it.
- Don't change the rubric, logic, labels, and cases all in one step; you lose attribution.
- Don't reach for a judged structure when a deterministic primitive settles the judgment.
- Don't claim the evaluator is created or updated; persistence is a separate save.
