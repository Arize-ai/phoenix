# DecisionBench (Hanno-Labs): metrics, aggregation, leaderboard

State as of 2026-12-07. Primary sources were read directly (raw files / git clones), not via summaries, unless marked "(via page summary)".
Commits read: `Hanno-Labs/decision-bench` @ `89aaa85` (2026-10-09), `Hanno-Labs/decision-bench-results` @ `e2d6a13` (2026-10-09), `Hanno-Labs/decision-bench-leaderboard` @ `1aa3f4d` (2026-09-28), HF dataset `Hanno-Labs/decision-bench` @ `071b7b2` (last modified 2026-09-27).

## Which metrics does DecisionBench officially define or report? Exact definitions

### Takeaway
DecisionBench reports exactly five numbers per result/view: accuracy (primary = all-row accuracy with unsupported/error rows counted as misses; plus supported-row accuracy), coverage, mean negative log-likelihood (soft-label cross-entropy, in nats), 15-bin equal-width top-label ECE, and mean latency. It does NOT define or report perplexity, Brier, AUROC, macro-F1, any ordinal metric (MAE/QWK/expected-score error), ranking metrics, or cost.

### Cited Findings
- Official metric statement (docs): "The primary metric is all-row accuracy: unsupported rows and errors count as misses. Each result also reports supported-row accuracy, coverage, negative log-likelihood, 15-bin top-label ECE, and latency. Views are available by task, family, domain, primitive, and candidate count." — [running_the_evaluation.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/running_the_evaluation.md)
- Prediction = argmax of the model's probability vector over the row's candidates; `correct = selected_id == example.gold_candidate_id`. Ties resolve to the first maximal index (Python `max`). — [scoring.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/scoring.py)
- NLL per row, exact code: `-sum(target * math.log(max(probability, 1e-15)) for target, probability in zip(example.gold_probabilities, prediction.probabilities))`, docstring "Return multiclass log loss for one row." Natural log (nats); predicted probabilities floored at 1e-15, so a single row's NLL caps at ln(1e15) ≈ 34.54. — [scoring.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/scoring.py)
- View-level NLL = arithmetic mean of per-row NLL over successful rows only (`mean_negative_log_likelihood = sum(nll)/len(records)` where records have `status == "ok"`). — [evaluate.py `summarize_raw`](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- ECE, exact code semantics: confidence = max predicted probability; `bin_index = min(int(confidence * bins), bins - 1)` with `bins = 15` (`ECE_BINS = 15`); ECE = Σ_bins (count/total) · |mean_accuracy − mean_confidence|; empty bins skipped; computed over successful rows only. Summary string: "15-bin equal-width top-label ECE over successful rows". — [evaluate.py `expected_calibration_error`](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- Primary accuracy: `benchmark_accuracy_counting_unsupported_as_incorrect = supported_accuracy * successful_rows / len(examples)`; `coverage = successful_rows / len(examples)`. — [evaluate.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- Latency = mean of per-row `latency_seconds` over successful rows (`mean_latency_seconds`). — [evaluate.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- Result-record schema fields (complete metric surface): top level `requested_rows, successful_rows, unsupported_rows, error_rows, coverage, primary_accuracy, supported_accuracy, mean_negative_log_likelihood, expected_calibration_error, mean_latency_seconds`; each view has exactly `rows, accuracy, mean_negative_log_likelihood, expected_calibration_error, mean_latency_seconds`. NLL constrained `>= 0`, ECE in [0,1]. — [result.schema.json](https://github.com/Hanno-Labs/decision-bench-results/blob/main/schemas/result.schema.json)
- PR #4: "The staged registry record continues to retain only the canonical five view metric fields." — [PR #4](https://github.com/Hanno-Labs/decision-bench/pull/4)
- Leaderboard UI tooltips: ECE = "Average gap between confidence and observed accuracy across 15 equal-width confidence bins. Lower is better. Unavailable when a suite excludes views because the aggregate cannot be reconstructed exactly." NLL = "Average negative log probability assigned to the gold answer, measured in nats. Lower is better. Aggregate views are weighted by successful rows." — [column-info.ts](https://huggingface.co/spaces/Hanno-Labs/decision-bench-leaderboard/blob/main/src/lib/column-info.ts)
- Ordinal scoring: the harness computes a per-row `expected_ordinal_score = Σ p_i · ordinal_value_i` and stores it in `ScoredPrediction`, but `summarize_raw` never aggregates it and there is no error metric against a gold ordinal value; ordinal rows are scored by the same argmax accuracy / NLL / ECE as everything else. — [scoring.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/scoring.py), [evaluate.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- Hanno Labs field note (via page summary, 2026-09-22): "Accuracy counts an unanswered or unsupported row as wrong."; "Calibration and NLL are computed over rows where the model returned a valid probability distribution."; NLL "measures the quality of the whole probability distribution" and "punishes a model especially hard when it is confidently wrong." — [hannolabs.ai field note](https://hannolabs.ai/field-notes/decisionbench)
- Model-emitted probability vectors from chat LLMs are normalised with `"prediction_normalization": "divide_positive_finite_values_by_sum"`; native decision APIs use `"native_probability_distribution"`. — [evaluate.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- Case-insensitive grep of all three cloned repos (excluding lockfiles and result JSON) for `perplex`, `brier`, `kappa`, `auroc`, `macro`: zero matches. `log loss` appears only in the NLL docstring and a test. — repos: [decision-bench](https://github.com/Hanno-Labs/decision-bench), [decision-bench-results](https://github.com/Hanno-Labs/decision-bench-results), [decision-bench-leaderboard](https://github.com/Hanno-Labs/decision-bench-leaderboard)

### Inferences
- Because NLL and ECE are averaged over successful rows only while primary accuracy is over all rows, a model with low coverage can show a good NLL/ECE on an easier subset; NLL/ECE are not comparable across models with different coverage (e.g. juspay/xor NLL 0.72 at 80.4% coverage vs Jev 2.43 at 100%).
- The 1e-15 floor makes NLL dominated by confident misses: Jev 1.13 has per-candidate-count views with mean NLL of exactly 34.5388 (`candidate_count:35`, 2 rows, accuracy 0) and 23.03 (`candidate_count:224`), i.e. rows where the gold option got ~0 probability. This explains how Jev can have 72% accuracy yet NLL 2.43 nats.
- No cost metric exists anywhere; latency is wall-clock per row for whatever serving setup the submitter used, so it is not hardware-normalised.

### Gaps
- No paper exists yet; README says "Until the benchmark paper is published, cite the repository". No formula is published in prose/LaTeX; the code above is the only exact definition.
- The hosted docs site (hanno-labs.github.io/decision-bench) was not fetched separately; the markdown sources in the repo `docs/` were read instead.

## How are the soft labels in `gold_probabilities` used?

### Takeaway
`gold_probabilities` is the target distribution in the NLL: the metric is the cross-entropy H(gold, pred) = −Σ_i gold_i · ln(max(pred_i, 1e-15)), not KL (the gold entropy is not subtracted). Accuracy and ECE ignore the soft labels and use only `gold_candidate_id`, which must be an argmax of `gold_probabilities`.

### Cited Findings
- NLL code uses `example.gold_probabilities` as `target` weights (see formula above). — [scoring.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/scoring.py)
- Schema validation: `gold_probabilities` must align to candidate order, sum to 1 (abs_tol 1e-6), and "gold_candidate_id must be an argmax of gold_probabilities". — [schemas.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/schemas.py)
- The results `eval.yaml` describes it as "soft-label NLL": "The native evaluator also reports soft-label NLL and 15-bin top-label ECE." — [decision-bench-results eval.yaml](https://github.com/Hanno-Labs/decision-bench-results/blob/main/eval.yaml)
- PR #57: "Native probability vectors, candidate order, soft-label NLL, 15-bin top-label ECE ... are retained." — [PR #57](https://github.com/Hanno-Labs/decision-bench/pull/57)
- Task contribution rule: every task must define "candidate semantics, gold candidate, and gold probability distribution". — [adding_a_task.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/contributing/adding_a_task.md)

### Inferences
- For one-hot gold rows the metric reduces to −ln p(gold) (matching the UI tooltip "negative log probability assigned to the gold answer"). For genuinely soft rows the minimum achievable NLL is the entropy of the gold distribution, not 0, so NLL is not zero-anchored on those rows.
- The UI tooltip wording ("assigned to the gold answer") is a simplification of the soft-label code.

### Gaps
- Could not determine what fraction of the 23,900 rows have non-one-hot `gold_probabilities`, or which tasks. The HF datasets-server API returned 503/422 on every attempt and the parquet was deliberately not downloaded. The `artifact/semantic_samples.json` file contains no `gold_probabilities` fields.

## How does it aggregate across 43 tasks, 3 primitives, 28 domains and candidate counts 2–255?

### Takeaway
Everything is micro-averaged (row-pooled). Each view (overall, suite, task, family, domain, primitive, candidate_count) is just the subset of rows with that attribute, and its metrics are plain row means. There is no macro-averaging over tasks, no normalisation by candidate count, and no chance/uniform baseline correction.

### Cited Findings
- `summarize_raw` appends each successful row to groups `overall`, `task:<name>`, `primitive:<p>`, `family:<f>`, `domain:<d>`, `candidate_count:<k>` and computes `accuracy`, `mean_negative_log_likelihood`, `mean_latency_seconds`, `expected_calibration_error` as per-group row means. — [evaluate.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/evaluate.py)
- View accuracies inside a record are supported-row accuracies (denominator = successful rows in that view); only the top-level `primary_accuracy` uses all requested rows. — [decision-bench-results scripts/common.py](https://github.com/Hanno-Labs/decision-bench-results/blob/main/scripts/common.py)
- A separate view `suite:DecisionBench(eng, v1)` = the 22,700 non-reasoning rows, recomputed from raw rows: "ECE is nonlinear, so it cannot be reconstructed by subtracting or averaging the overall and reasoning-family ECE values." — [results.py](https://github.com/Hanno-Labs/decision-bench/blob/main/src/decision_bench/results.py), [PR #8](https://github.com/Hanno-Labs/decision-bench/pull/8)
- Docs: "The primary full-suite leaderboard uses all 23,900 frozen rows. ... Reasoning and ordinary task aggregates are reported separately when a result contract distinguishes them." — [selecting_tasks.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/selecting_tasks.md)
- Field note (via page summary): the standard applied suite is 22,700 rows and the 1,200-row reasoning track "is kept out of the headline number"; "The aggregate is a map. The task is the unit of evidence." — [hannolabs.ai field note](https://hannolabs.ai/field-notes/decisionbench)
- Hosted Svelte leaderboard (an MTEB-frontend fork) fills the "Mean (Task)" and "Mean (TaskType)" columns with the same pooled number: `meanTask: score, meanTaskType: score` where `score = current?.primary_accuracy`; rank is a sort on that value. Derived suite NLL/latency are row-weighted (`weightedMetric` multiplies by `successful_rows`). — [service.ts](https://github.com/Hanno-Labs/decision-bench-leaderboard/blob/main/src/lib/data/service.ts)
- Row distribution in the Jev record shows how unbalanced the pooling is: primitives 6,388 binary / 15,814 candidate_selection / 1,698 ordinal; candidate_count 2 → 6,962 rows, 4 → 4,908 rows, 151 → 1,077, 128 → 562, 255 → 537; 70 distinct candidate-count views. — [typesafe__jev-1.13 DecisionBench.json](https://github.com/Hanno-Labs/decision-bench-results/blob/main/results/typesafe__jev-1.13/openrouter-service-snapshot-2026-09-21/DecisionBench.json)
- Dataset manifest: 43 `task_ids` but 41 `task_names`; 27 families; 28 domains; result records carry 41 `task:` views. — [manifest.json](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/manifest.json)
- Composition: 20,000 "canonical" rows (9 families) + 2,700 applied-task-suite rows (27 tasks × 100) + 1,200 reasoning rows (FinQA 400, FOLIO 200, MuSiQue 600). — [manifest.json](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/manifest.json), [reasoning-suite manifest](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/provenance/reasoning-suite/manifest.json)

### Inferences
- The headline number is dominated by candidate_selection (66% of rows) and by the 20,000 canonical rows; ordinal_scoring is 7% of rows. The 27 applied tasks with 100 rows each contribute 0.4% each.
- Raw NLL is not comparable across candidate counts: uniform guessing gives ln 2 = 0.69 on binary rows but ln 255 = 5.54 on 255-way rows, and DecisionBench does nothing to correct for it. The `candidate_count:<k>` views are the only tool offered for controlling this.
- The "Mean (Task)" column label in the hosted UI is inherited MTEB terminology and is misleading: it is pooled row accuracy, not a mean of per-task accuracies.

### Gaps
- No documented rationale for choosing micro over macro averaging was found.
- Which two task IDs share a task name (43 vs 41) was not resolved.

## Where is the leaderboard, which models are on it, with which scores and columns?

### Takeaway
The leaderboard is the HF Space `Hanno-Labs/decision-bench-leaderboard`, generated from the Git registry `Hanno-Labs/decision-bench-results` (60 result records, 56 model revisions, last commit 2026-10-09). The Space's runtime stage was `PAUSED` when queried on 2026-12-07, so the numbers below are read from the registry. Hanno's own Bosun v3.1 models lead; Jev 1.13 is 8th overall; `gpt-6-luna` and `gemini-decision-1` are NOT on the board (the OpenAI entry is `openai/gpt-5.6-luna`; there is no Google entry).

### Cited Findings
- Space: https://huggingface.co/spaces/Hanno-Labs/decision-bench-leaderboard, sdk docker, created 2026-09-21, last modified 2026-09-28, `runtime.stage = PAUSED`. — [HF API](https://huggingface.co/api/spaces/Hanno-Labs/decision-bench-leaderboard)
- "Reviewed result records are published from Hanno-Labs/decision-bench-results". — [Space README](https://huggingface.co/spaces/Hanno-Labs/decision-bench-leaderboard/blob/main/README.md)
- Mirror dataset `Hanno-Labs/decision-bench-results` on HF (config `results` → `leaderboard.parquet`; last modified 2026-10-09). — [HF dataset](https://huggingface.co/datasets/Hanno-Labs/decision-bench-results)
- Flat leaderboard columns: `model, tags, revision, submitted_at, model_type, model_url, adapter, probability_source, open_weights, parameter_count, benchmark, benchmark_version, dataset_revision, view, view_kind, view_name, requested_rows, successful_rows, unsupported_rows, error_rows, coverage, primary_accuracy, supported_accuracy, mean_negative_log_likelihood, expected_calibration_error, mean_latency_seconds, artifact_uri, artifact_manifest_sha256, result_path`. — [scripts/common.py](https://github.com/Hanno-Labs/decision-bench-results/blob/main/scripts/common.py)
- Hosted UI columns: Rank, Model, tags, parameters, openness, Mean (Task), Mean (TaskType), ECE, NLL, plus per-task scores; catalog offers "DecisionBench(eng, v1)", 28 domain-specific benchmarks and "DecisionBench(Reasoning, eng, v1)". — [SummaryTable.svelte](https://github.com/Hanno-Labs/decision-bench-leaderboard/blob/main/src/lib/components/SummaryTable.svelte), [benchmark-catalog.json](https://huggingface.co/spaces/Hanno-Labs/decision-bench-leaderboard/blob/main/static/benchmark-catalog.json)
- `model_type` is one of `decision-model`, `language-model`, `classifier`; only tag is `compact`. — [result.schema.json](https://github.com/Hanno-Labs/decision-bench-results/blob/main/schemas/result.schema.json)
- `compact` tag: "A result tagged `compact` uses a shorter rendering of the same benchmark rows, preserving candidate meaning, gold labels, and scoring." Tagged and untagged results for the same revision coexist. — [results README](https://github.com/Hanno-Labs/decision-bench-results/blob/main/README.md); dataset card: "Result records using them carry the `compact` tag on the leaderboard; untagged results use the standard fields." — [dataset card](https://huggingface.co/datasets/Hanno-Labs/decision-bench)
- Overall view (all 23,900 rows), computed by me from the registry JSON files, top entries and vendor baselines. Columns: primary acc / coverage / supported acc / NLL / ECE / mean latency s / type. — [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results)

| # | Model | Primary acc | Coverage | Supported acc | NLL | ECE | Latency s | Type |
|---|---|---|---|---|---|---|---|---|
| 1 | Hanno-Labs/bosun-v3.1-1.7b | 0.8490 | 1.000 | 0.8490 | 0.4776 | 0.0497 | 0.037 | decision-model |
| 2 | Hanno-Labs/bosun-v3.1-0.6b | 0.8118 | 1.000 | 0.8118 | 0.6491 | 0.0659 | 0.054 | decision-model |
| 3 | mohit67890/imajev-4b (c9e5f13) | 0.7969 | 1.000 | 0.7969 | 0.6938 | 0.0689 | 2.08 | decision-model |
| 4 | mohit67890/imajev-4b (712891d) | 0.7755 | 0.978 | 0.7933 | 0.6629 | 0.0237 | 1.59 | decision-model |
| 5 | EldanRing/Winnow-12B | 0.7665 | 1.000 | 0.7665 | 1.0690 | 0.1417 | 2.77 | decision-model |
| 6 | ekzhang/openjev-sglang (Qwen3.6-35B-A3B) | 0.7482 | 1.000 | 0.7482 | 1.0419 | 0.1088 | 1.08 | language-model |
| 7 | z-ai/glm-5.3-flash | 0.7409 | 0.996 | 0.7436 | 3.0003 | 0.1275 | 6.33 | language-model |
| 8 | typesafe/jev-1.13 | 0.7203 | 1.000 | 0.7203 | 2.4330 | 0.1283 | 0.27 | decision-model |
| 9 | deepseek/deepseek-v4.1-flash | 0.7100 | 0.998 | 0.7114 | 2.4990 | 0.1234 | 9.75 | language-model |
| 10 | openai/gpt-5.6-luna | 0.6990 | 1.000 | 0.6993 | 3.1538 | 0.2034 | 2.51 | language-model |
| 23 | juspay/xor | 0.6102 | 0.804 | 0.7593 | 0.7231 | 0.0409 | 0.97 | decision-model |
| 25 | togethercomputer/Tev1-4B-experimental | 0.5816 | 0.803 | 0.7243 | 0.9006 | 0.1115 | 0.063 | language-model |
| 29 | MoLeMo-Lab/mojev | 0.5616 | 1.000 | 0.5616 | 1.3832 | 0.0876 | 0.095 | decision-model |
| 32 | bespokelabs/Bespoke-Nimble-9B | 0.5417 | 0.767 | 0.7067 | 1.2675 | 0.1793 | 0.069 | decision-model |
| 58 | fastino/GLiNER2.5-Decide (untagged) | 0.2542 | 0.654 | 0.3889 | 1.4501 | 0.1895 | 0.041 | classifier |
| 60 | altslate/certo-decision-model | 0.2333 | 1.000 | 0.2333 | 2.0510 | 0.0414 | 0.36 | decision-model |

- Other models present (ranks 11–60): razorback16/openjev, ZefanCai/Open-Jev-9B and -2B, Davipar/djev-dev, jaredpalmer/kev-4b/-8b/-0.6b/-0.5b, zeroentropy/zerank-2-reranker, mmastrac/djev-spark, kshetrajna12/reflex-qwen3.5-4b-lora and reflex-27b, FINAL-Bench/ZTC-Judge-9B/-4B, llm-semantic-router/Decision-1.0-Eos-0.8B, Mapika/decider-2b and -35b-a3b, Qwen/Qwen3-Reranker-4B, TheoLeeCJ/SemIf, IkerMoel/open-alternative-jev, zhengxuyu/litjev, cua-ai/cua-s1-4b-0.2, Octalab-Inc/jqv, isHeSatoshi/smalljev-semantic-v9, deepanwadhwa/OpenDecision, mixedbread-ai/mxbai-rerank-base-v2, BAAI/bge-reranker-v2-m3, featherless-ai/simplejev (2), KaLM-Embedding rerankers (2), convaiinnovations/laya and laya-typed-decisions (each with a `compact` twin), com-kotobalabs/open-jev-deberta-v3-large, C-Tianyu/NanoJev, fastino gliner2/2.5 (4) plus GLiNER2.5-Decide `compact`, heman10x/rlcd-modernbert-151m, Alibaba-NLP/gte-reranker-modernbert-base. — [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results)
- Per-primitive supported accuracy (binary / candidate_selection / ordinal): Bosun 1.7B 0.922 / 0.842 / 0.638; Jev 1.13 0.592 / 0.801 / 0.451; GPT-5.6 Luna 0.837 / 0.669 / 0.459; GLM-5.3-Flash 0.890 / 0.713 / 0.479. Jev per-primitive NLL: 0.655 / 2.245 / 10.870; ECE 0.157 / 0.099 / 0.354. — [jev record](https://github.com/Hanno-Labs/decision-bench-results/blob/main/results/typesafe__jev-1.13/openrouter-service-snapshot-2026-09-21/DecisionBench.json), [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results)
- Standard applied suite (22,700 rows, the headline in the field note) vs reasoning track (1,200 rows), supported accuracy / NLL: Bosun 1.7B 0.8729 / 0.4328 vs 0.397 / 1.323; Jev 1.13 0.7190 / 2.5315 vs 0.745 / 0.570; GPT-5.6 Luna 0.6907 / 3.2748 vs 0.862 / 0.865; GLM-5.3-Flash 0.7369 / 3.1237 vs 0.871 / 0.669; imajev-4b (c9e5f13) 0.7965 / 0.7066 vs 0.806 / 0.452. — [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results)
- Field note table (2026-09-22, via page summary) matches the suite view: Bosun 1.7B 87.29% / ECE 0.0397 / NLL 0.4328; Bosun 0.6B 83.20%; GLM-5.3-Flash 73.41%; Jev 1.13 71.90% / 0.1344 / 2.5315; DeepSeek-V4.1-Flash 70.68%; GPT-5.6 Luna 69.04% / 0.2077 / 3.2748; Bespoke Nimble 9B 55.48% at 77.19% coverage. — [hannolabs.ai field note](https://hannolabs.ai/field-notes/decisionbench)
- Jev was run via `jev-openrouter-decisions-v2` adapter, probability source `native-decisions-probability-distribution`, dated service snapshot 2026-09-21; Luna/GLM/DeepSeek via `openrouter-chat-completions-json-schema-reasoning-aware-v1` with `model-emitted-complete-candidate-probability-vector` (the LLM writes its own probabilities as JSON; not logprobs). Docs example runs Luna with `--reasoning-effort minimal`. — [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results), [running_the_evaluation.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/running_the_evaluation.md)
- Most records pin dataset revision `b7c8107…`; `compact` records pin `071b7b2…` (the current HF head). — [results directory](https://github.com/Hanno-Labs/decision-bench-results/tree/main/results)

### Inferences
- The board had no merges after 2026-10-09 despite open evaluation requests and adapter PRs through 2026-11-23 (issues #55, #59–#62), and the Space is paused; the project looks dormant or at least stalled as of December 2026.
- LLM baselines' NLL/ECE measure self-reported verbalised probabilities, not token likelihoods, so their NLL (≈2.5–3.2) is not comparable in kind to logit-readout models.
- Many low-coverage entries are capped by a 26-candidate (option-letter) limit, which removes the high-candidate-count rows and flatters their supported-row NLL.

### Gaps
- Could not view the live Space UI (paused), so the rendered table/ordering was reconstructed from the registry and the UI source, not observed.
- No record exists for `gpt-6-luna`, any Gemini model, or `gemini-decision-1` in the registry; the strings `gemini` / `gpt-6` occur only in a CI workflow lockfile and a UI test fixture. Whether anyone has run them elsewhere is unknown.
- Per-task tables for all 60 records were not transcribed (available in each `DecisionBench.json` under `views`).

## Is there an official evaluation harness, and what does it compute?

### Takeaway
Yes: `decision-bench` (Apache-2.0, pip-installable from GitHub, v0.1.0, CLI `decision-bench`), running on Inspect AI since 2026-10-09. The dataset-repo `eval.yaml` is only a minimal HF benchmark registration stub; the richer `eval.yaml` in the results repo registers exact-match accuracy with Inspect's stock `generate`/`exact` components, while NLL/ECE live only in the harness's own artifacts.

### Cited Findings
- Install: `pip install git+https://github.com/Hanno-Labs/decision-bench.git`; repo description "Open benchmark runtime for document-grounded decision models"; license Apache-2.0; `CITATION.cff` version 0.1.0, date-released 2026-09-21, author Stephen Solka. — [README](https://github.com/Hanno-Labs/decision-bench), [CITATION.cff](https://github.com/Hanno-Labs/decision-bench/blob/main/CITATION.cff)
- Runners: `run-hf`, `run-public-hf`, `run-nimble-hf`, `run-jev-openrouter`, `run-system-one-http`, `run-openrouter` (JSON-schema probability vector), `run-openrouter-top-logprobs`; plus `stage-result`, `leaderboard`. — [models.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/overview/models.md)
- "DecisionBench evaluates model-native decision probabilities. It does not treat arbitrary generated text as a comparable score." — [running_the_evaluation.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/running_the_evaluation.md)
- "All evaluation commands execute through Inspect AI. ... The task uses Inspect's built-in `generate` and `exact` components. Candidate IDs are reversibly encoded as `dbid` plus lowercase UTF-8 hex ... The native request, full probability vector, original IDs, NLL, and ECE remain in the run artifacts." Each run writes `raw.jsonl`, `summary.json`, `manifest.json`, and Inspect `.eval` logs. — [running_the_evaluation.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/running_the_evaluation.md)
- Dataset-repo `eval.yaml` in full: `name: DecisionBench (eng, v1)`, `description: Decision model evaluation across applied and reasoning tasks.`, one task `id: DecisionBench, config: default, split: eval`. No metric is declared there. — [eval.yaml](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/eval.yaml)
- Results-repo `eval.yaml`: "Primary accuracy on the frozen 23,900-row DecisionBench v1.0 suite. Native decision probabilities select a candidate; unsupported rows count as incorrect. ... The native evaluator also reports soft-label NLL and 15-bin top-label ECE."; `evaluation_framework: inspect-ai`, solver `generate`, scorer `exact`. — [eval.yaml](https://github.com/Hanno-Labs/decision-bench-results/blob/main/eval.yaml)
- "Native Hugging Face leaderboard activation is subject to Hugging Face's benchmark allowlisting." and Inspect registration does not "imply a Hugging Face verified badge". — [dataset_card.md](https://github.com/Hanno-Labs/decision-bench-results/blob/main/dataset_card.md)
- Results CI "validates schema, directory identity, revisions, duplicate records, and metric arithmetic"; each PR gets an automatic comparison "with the pinned Jev and Luna reference results" (`typesafe/jev-1.13`, `openai/gpt-5.6-luna`), "a review aid, not a score threshold." — [submitting_results.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/contributing/submitting_results.md), [compare_results.py](https://github.com/Hanno-Labs/decision-bench-results/blob/main/scripts/compare_results.py)
- Comparability rule: "Comparable results must share the same benchmark revision and declared view. Every record preserves the model revision, adapter, probability source, prompt contract, eligibility definition, truncation policy, and row counts." — [running_the_evaluation.md](https://github.com/Hanno-Labs/decision-bench/blob/main/docs/get_started/usage/running_the_evaluation.md)

### Inferences
- HF-native "eval results" for this benchmark can only carry exact-match accuracy; NLL/ECE are outside the HF registration.
- A third-party evaluator (e.g. Phoenix) can reproduce the official numbers from `gold_candidate_id` + `gold_probabilities` with ~20 lines of code, given a full probability vector per row.

### Gaps
- Whether HF has allowlisted DecisionBench as a native benchmark leaderboard was not verified.
- No PyPI package was found or checked; install is documented only via git URL.

## Who is Hanno-Labs, and is the benchmark affiliated with a vendor?

### Takeaway
Hanno Labs (hannolabs.ai) is a small company building AI models/systems for regulated industries; it also publishes its own decision models (Bosun), which top its own leaderboard. No affiliation with TypeSafe (Jev's vendor), OpenAI or Google is stated; Jev and Luna are used as pinned reference baselines. The only announcement found is Hanno's field note of 2026-09-22; there is no paper.

### Cited Findings
- HF org "Hanno Labs": 3 members, 17 models, 11 datasets, 4 Spaces, not verified. — [HF org API](https://huggingface.co/api/organizations/Hanno-Labs/overview)
- GitHub org created 2026-06-10, blog `https://hannolabs.ai/`, 11 public repos including forks of `mteb`, `results`, and `jev-compatible-server`, `decision-bench`, `decision-bench-results`, `decision-bench-leaderboard`. — [GitHub org](https://github.com/Hanno-Labs)
- Site describes proprietary AI models and systems for highly regulated industries; products Hey Lefty, Standd, Hanno:Biopharma (via page summary). — [hannolabs.ai](https://hannolabs.ai/)
- Field note "DecisionBench: an open benchmark for Jev and decision models", 2026-09-22; says the benchmark borrows its shape from MTEB; Bosun is Hanno's "open reference family" built on Qwen3 with 256 decision tokens; Bosun "trained on the same broad task families represented in the standard benchmark", so results are "held-out rows from seen families, not an unseen-task OOD result"; Bosun training data not released; no TypeSafe affiliation mentioned (via page summary). — [hannolabs.ai field note](https://hannolabs.ai/field-notes/decisionbench)
- Nearly all commits/PRs/issues in the tracker are by GitHub user `trashhalo`; citation author is Stephen Solka. — [issue tracker](https://github.com/Hanno-Labs/decision-bench/issues), [CITATION.cff](https://github.com/Hanno-Labs/decision-bench/blob/main/CITATION.cff)
- The leaderboard is "a maintained fork of the Apache-2.0 licensed MTEB leaderboard frontend". — [leaderboard README](https://github.com/Hanno-Labs/decision-bench-leaderboard)
- 20,000 canonical rows were LLM-paraphrased with `unsloth/Qwen3.8-27B-NVFP4` (schema `decision-bench-paraphrase-v2`, "semantic_verification": "all_rows_same_model_independent_call_without_gold"); the 2,700 applied-suite rows are LLM-generated by the same model (`decision-bench-generation-v1`); compact fields were "generated with Qwen". — [build_summary.json](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/artifact/provenance/build_summary.json), [applied-task-suite manifest](https://huggingface.co/datasets/Hanno-Labs/decision-bench/blob/main/provenance/applied-task-suite/manifest.json), [dataset card](https://huggingface.co/datasets/Hanno-Labs/decision-bench)
- A contributor disclosed that "one upstream source of DecisionBench, banking77, is also in our training data". — [issue #47](https://github.com/Hanno-Labs/decision-bench/issues/47)
- Name collision: an unrelated arXiv paper "DecisionBench: A Benchmark for Emergent Delegation in Long-Horizon Agentic Workflows" (2605.19099) exists. — [arXiv 2605.19099](https://arxiv.org/abs/2605.19099)

### Inferences
- Conflict of interest: the benchmark owner's own models rank #1–#2 on the standard suite and were trained on the same task families; on the held-out-style reasoning track they score ~0.40–0.43 against Jev's 0.745 and Luna's 0.862. Treat the headline ranking with caution.
- The benchmark is vendor-independent of TypeSafe/OpenAI/Google but not vendor-neutral.

### Gaps
- `y0usaf/pi-jev` (said to appear in the dataset's `source_json` column): not found in any manifest, provenance file, or the three GitHub repos; could not inspect dataset rows (datasets-server errors), so the reference and what it implies about row provenance are unverified.
- No team/people page, funding, or location information was found for Hanno Labs.
- Social posts (LinkedIn/X) surfaced in search were not opened; no independent third-party analysis of the benchmark was found.

## Does DecisionBench or discussion around it use perplexity or log-loss normalised by ln(number of options)?

### Takeaway
No. Neither perplexity nor any candidate-count-normalised log-loss appears in the harness, results schema, leaderboard UI, dataset files, field note, or the 62 issues/PRs. NLL is reported raw, in nats.

### Cited Findings
- No match for `perplex` in any of the three repos; no chance/uniform baseline in metric code (the only `uniform` hits are a reasoning-effort policy name, a test, and UI code). — [decision-bench](https://github.com/Hanno-Labs/decision-bench), [decision-bench-results](https://github.com/Hanno-Labs/decision-bench-results), [decision-bench-leaderboard](https://github.com/Hanno-Labs/decision-bench-leaderboard)
- Keyword scan of all 62 issues/PRs (titles + bodies) for perplexity / log-loss / Brier / normalisation by options: only NLL, ECE and calibration (temperature) mentions; `normaliz` hits refer to ID/probability normalisation, not metric normalisation. Dataset discussions are disabled on HF. — [issue tracker](https://github.com/Hanno-Labs/decision-bench/issues), [HF discussions API](https://huggingface.co/api/datasets/Hanno-Labs/decision-bench/discussions)
- Field note does not discuss perplexity or normalisation by number of options (via page summary). — [hannolabs.ai field note](https://hannolabs.ai/field-notes/decisionbench)

### Inferences
- A per-row perplexity exp(NLL) or a normalised NLL / ln(K) (1.0 = uniform guessing) would be a new, non-official derived metric. It can be derived only from row-level outputs: the published per-view means cannot be converted exactly because views mix candidate counts, except the `candidate_count:<k>` views, where mean NLL / ln(k) is exact (e.g. Jev: k=2 → 0.601/0.693 = 0.87; k=255 → 0.696/5.541 = 0.13; k=4 → 4.92/1.386 = 3.55).
- exp(mean NLL) of the overall view (Jev: e^2.433 ≈ 11.4 "effective options") is computable but is dominated by rows clamped at 1e-15.

### Gaps
- Comments on individual issues/PRs (e.g. the 19 comments on PR #59) were not read; a metric discussion there is possible but unlikely given titles.
