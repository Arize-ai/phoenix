# Independent (non-vendor) evaluations of decision models and the metrics they used (state as of 2026-12-07)

Scope: TypeSafe Jev, OpenAI Decisions API (`gpt-6-luna`), Google Gemini Decisions API (`gemini-decision-1`). Vendor evaluations and DecisionBench are out of scope and appear only where an independent page re-reports them.

Reading notes for the report writer:
- Every page was read through a fetch tool that summarises the page. Numbers below are as the summariser returned them; I did not see raw HTML. Items marked UNVERIFIED come from search snippets only (page not opened, or 403/404).
- "Independent" is graded per source: (I) no stake found, (M) marketing/SEO page with no original measurement, (C) conflict of interest or possible conflict.

## 1. What did the known write-ups measure, and with which metrics?

### Takeaway
Of the eight named URLs, four contain original measurements (Anthus article, Hard-Decisions benchmark page, Classmethod DevelopersIO, DataCamp tutorial) and one a three-call smoke test (KDnuggets); eesel, i-SCOOP and innFactory are explainer/marketing pages that only re-report Google's figures. The measured ones use accuracy, top-label ECE, AUROC of confidence vs correctness, error rate at high stated confidence, threshold/coverage tables, count of exact 0/1 probabilities, latency and cost. None uses log-loss, perplexity or Brier.

### Cited Findings

**(a1) Anthus, "The OpenAI Decisions API Needs a Confidence You Can Trust", 2026-10-01 (C? see Gaps)**
- Tested general GPT-6 Luna through the chat endpoint with a strict schema and `logprobs`, not the Decisions API (undocumented at the time); the answer-token probability is used as Luna's confidence — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Data: 3,600 ProofWriter problems, 1,800 open-world (true/false/unknown) + 1,800 closed-world (true/false), ~300 per proof depth 0–5; gold labels recomputed with an independent solver; one request per problem, same wording for all models, zero-shot, reasoning off — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Models: Jev, Kev-0.8B, Kev-4B, Laya, GPT-6 Luna — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Metrics: accuracy overall and per depth with 95% intervals; ECE; AUROC (confidence separating right from wrong), also per depth; accuracy inside stated-confidence bands; share of wrong answers stated at >=95%; answer flip rate when asked twice; probability mass covered by returned alternatives — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Results: accuracy Luna 64.1% / 65.0% vs Jev 83.8% / 89.3% (open / closed); depth 5 Luna 46% / 45% vs Jev 81% / 89% — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Calibration: Luna stated >=99% on 2,672 of 3,600 answers and was right on 68% of them; Jev stated >=99% on 1,667 and was right on 98.9%. ECE Luna 0.32 on both tasks, Jev 0.04 and 0.03. AUROC Luna 0.66 / 0.68, Jev 0.85 / 0.86; Luna AUROC falls from 0.88 (depth 0) to 0.51 (depth 5). 78% of Luna's wrong answers were stated at >=95% (Jev 7% and 17%) — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Stability: Luna changed its answer on 10% of questions when asked twice, Jev 2–3%; 137 Luna replies were not its most probable answer (default sampling) — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- No Brier, log-loss, NLL, perplexity or uniform-guess baseline anywhere in the article — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Stated caveats: specialised Luna behind the Decisions API may differ; ProofWriter is synthetic; reasoning-on untested — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)

**(a2) Hard-Decisions benchmark page, "OpenAI Decisions API benchmark: accuracy, confidence and speed", results computed 2026-11-16, commit b324cd3, marked "v0.1.0, unreleased" (C? see Gaps)**
- Site is made by Anthus AI Solutions, which sells decision-model consulting; no individual author — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Same 3,600 ProofWriter items (open-world depth 5 has 289). Models: OpenAI Decisions API (`gpt-6-luna`), Jev, GPT-6 Luna chat (reasoning off); calibration table adds GLiDE, GLiNER2.5-Decide, Kev-0.8B/4B/9B, Laya — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Accuracy (open / closed): Decisions API 54.0% / 56.3%; Jev 83.8% / 89.3%; Luna chat 64.1% / 65.0%. The Decisions API scored 10.1 and 8.7 points below the same model name on the chat endpoint; the page says it does not know why — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Baseline used: "best constant guess" 33.3–34.9% on open world (a majority-class baseline for accuracy, not a uniform-probability baseline for a scoring rule) — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Error-pattern metric: confusion shares, e.g. Decisions API answered "unknown" for 50% of true items and 65% of false items (Jev 10% / 10%) — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Calibration table columns are ECE / share of wrong answers at >=95% / share of wrong answers at >=99% / AUROC. Open world: Decisions API 0.347 / 49.0% / 28.4% / 0.572; Jev 0.041 / 7.2% / 1.4% / 0.849; Luna chat 0.316 / 75.5% / 62.1% / 0.662. Closed world: Decisions API 0.312 / 34.6% / 11.7% / 0.622; Jev 0.028 / 17.1% / 7.3% / 0.858; Luna chat 0.318 / 80.6% / 69.2% / 0.679 — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Mean confidence vs accuracy for the Decisions API: 88.2% vs 54.0% (open), 87.4% vs 56.3% (closed) — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Granularity: Decisions API confidence took only 64 (open) and 51 (closed) distinct values because probabilities are rounded to two decimals — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Latency: median 219 ms, p90 379 ms, 8 parallel requests, network included. Cost: 1,225,129 input tokens, $0.12 total; reported as $34 per million decisions and $62 per million correct decisions — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Stated caveats: synthetic data possibly seen in training; single prompt wording; each item sent once (no repeatability for the Decisions API); latency not comparable with local models; list prices — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)

**(b) Classmethod DevelopersIO, Keima Kawada, 2026-11-14 (I)**
- Compared Gemini Decision 1, Jev and OpenAI Decisions API on 107 author-built pairs of document field values (dates, separators, JP/EN names, OCR misreads, missing values, totals vs line items); two yes/no questions per pair (exact match, semantic match), asked in Japanese; semantic set 106 cases (69 same, 37 different); single run on 2026-11-13 — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Metrics: count correct at yes-probability threshold 0.8; "slip-throughs" (judged same when actually different, i.e. false positives); probability histogram in five ranges; count of probabilities exactly 0 or 1; threshold sweep 0.5–0.95; median latency; tokens and cost — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Results at 0.8 (Gemini / Jev / OpenAI): exact match 105 / 106 / 107 of 107; semantic 94 / 100 / 96 of 106; slip-throughs 3 / 1 / 3; median latency 538 / 227 / 335 ms; cost for 107 cases $0.0037 / $0.0027 / $0.0060 — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Exactly 0 or 1 among 106 semantic probabilities: Gemini 0, Jev 0, OpenAI Decisions API 83 — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Probabilities in the 0.2–0.8 middle range: Gemini 10, Jev 17, OpenAI 6 — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Example of a confident error: `1,250.00` vs `1,250.00 USD` (expected different) got 1.00 from the OpenAI Decisions API, 0.88 Gemini, 0.91 Jev — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- No ECE, Brier, log-loss or AUROC; machine-translated page — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)

**(c) DataCamp tutorial, Aashi Dutt, 2026-11-16 (I; small original measurement)**
- Gemini Decision 1 vs Gemini 3.5 Flash-Lite (generative baseline) on Banking77 test split reduced to 12 intents, 180 messages (15 per intent), Colab notebook; no Jev or gpt-6-luna — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Metrics (Decision 1 vs Flash-Lite): accuracy 84.4% vs 83.9%; median latency 325 vs 1,068 ms; p90 412 vs 6,483 ms; ECE 0.050 vs 0.124; mean confidence 0.867 vs 0.957; cost $0.034 vs $0.147 per 1,000 requests — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Selective prediction: at a 0.90 threshold Decision 1 kept 63.3% of messages at 95.6% accuracy; mean confidence 0.901 when correct vs 0.686 when wrong — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Flash-Lite's self-reported confidence took 9 distinct values over 180 answers, 158 of them >=0.95 — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Author's caveat: "These results come from one task, one dataset, and a small number of runs from a Colab notebook." — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)

**(d) eesel blog, no named author, 2026-11-12, updated 2026-11-24 (M)**
- No original measurements; cost arithmetic and Google's figures only; says Google's calibration chart "hasn't been reproduced independently yet". Price table: Gemini Decision 1 $0.10, GPT-6 Luna $0.10, Jev $0.042 per 1M input tokens — [eesel](https://www.eesel.ai/blog/gemini-decisions-api)
- Notes that `choice` questions always spread probability over the options even when none fits — [eesel](https://www.eesel.ai/blog/gemini-decisions-api)

**(e) i-SCOOP, Tom Cuylaerts, 2026-11-12 (M)**
- No original benchmarks; spec and price comparison of Gemini Decision 1, OpenAI Decisions API, Jev, Strands Decider 2B; states no independent tests of Google's calibration claim exist yet — [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)
- Reports that Gemini yes/no answers stay between 0.01 and 0.99 and choice answers always sum to 1 — [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)
- Quotes Omdia analyst Lian Jye Su (via InfoWorld) that a confidence score alone does not prove a decision is trustworthy under drift or manipulated inputs — [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)

**(f) KDnuggets, Shittu Olumide, 2026-11-18 (I; smoke test only)**
- Three calls (Google quickstart, image example, one ambiguous support message), Gemini Decision 1 only. Metrics: median latency 407 / 574 / 1,343 ms, input tokens, cost per call (~$0.000017 text). No accuracy or calibration statistics — [KDnuggets](https://www.kdnuggets.com/introducing-gemini-decision-1-a-model-that-picks-answers-instead-of-writing-them)
- Could not reproduce Google's 150–250 ms figure for images; warns that code reading only the `choice` winner treats uncertain cases as confident — [KDnuggets](https://www.kdnuggets.com/introducing-gemini-decision-1-a-model-that-picks-answers-instead-of-writing-them)

**(g) innFactory model page, updated 2026-11-30 (M)**
- No original measurements; "All figures come from Google; independent evaluations are not yet available." — [innFactory](https://innfactory.ai/en/ai-models/google-gemini-decision-1/)

### Inferences
- The only hard-number evidence on gpt-6-luna overconfidence from the named list comes from two places: Hard-Decisions (ECE 0.31–0.35, mean confidence ~88% at ~55% accuracy) and Classmethod (83 of 106 probabilities exactly 0 or 1).
- innFactory's "no independent evaluations" statement (29 Nov) is contradicted by Classmethod (14 Nov) and DataCamp (16 Nov), which predate it; treat it as an uninformed marketing statement.

### Gaps
- Who makes Jev relative to Anthus is unresolved. The summariser of the Hard-Decisions page called Jev "the site's own model" and listed a competing-vendor conflict; the Anthus article names no maker and has no disclosure; every other source attributes Jev to TypeSafe AI. I could not confirm whether Anthus has a commercial tie to Jev. Treat both Anthus pages as possibly conflicted.
- Whether Hard-Decisions publishes further pages (e.g. Gemini Decision 1) was not checked.

## 2. What other independent comparisons exist?

### Takeaway
Beyond the named URLs there is a third-party index (Artificial Analysis Decision Index), a leaderboard aggregator (BenchLM, citing JevBench), several arXiv papers from academic or independent authors, an Amplitude engineering blog on Jev, and a Towards AI post comparing all three APIs. Only the Classmethod post and the Towards AI post (unverified) cover all three target models head to head; no academic paper found includes `gemini-decision-1`. No measurements from Arize/Phoenix, LangSmith, Braintrust or Patronus, and no Hacker News/Reddit thread with numbers, were found.

### Cited Findings

**Artificial Analysis Decision Index (I, third-party index)**
- Decision Index = weighted average of the Decision Score on AA-Paperclip, EvalSafe-O*NET-AA, When2Call, AA-Omniscience-Decision v1.1, HLE-MultiChoice v1.1, plus a Symmetry Score on AA-Symmetry v1.1; weights not shown on the model page — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions)
- Decision Score per question = 50 × (1 + c − (p − c)²), p = probability given to the chosen answer, c = 1 if right else 0; i.e. accuracy minus top-label Brier, rescaled to 0–100 — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions)
- Symmetry Score = 0 if the top option changes under rewording, otherwise one minus the range of that option's probability across forms, scaled above chance — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions)
- Also shown: accuracy (argmax), Brier (top-label), reliability chart in 0.1 bins with at least 20 answers and declined answers excluded, cost per 1M tasks, median ms per task. ECE is not shown — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions)
- GPT-6 Luna (Decisions): Decision Index 60, rank 25 of 27 (median 66); $339 per 1M tasks; 206 ms per task. Jev 1.14 and Gemini Decision 1 appear on the calibration chart but their scores were not on this page — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions)
- UNVERIFIED (search snippet): arXiv 2611.05553 cites the Decision Index as 48 for "Luna Decisions" vs 57 for Jev, which conflicts with the 60 above (possibly a different index version) — [arXiv 2611.05553](https://arxiv.org/pdf/2611.05553)

**BenchLM "Best AI decision models" (aggregator; JevBench v1.5.4 retrieved 2026-12-06)**
- JevBench (Florian Standhartinger and contributors, MIT) composite is an index combining intelligence, calibration, speed and cost; formulas not given on the page. Jev 1.13.0: 72.13 (#3), sub-scores intelligence 72.00, calibration 88.03, speed 83.81, cost 54.73. GPT-6 Luna (generative, low effort) 40.48. Gemini Decision 1 has no JevBench rank; Jev 1.14 not mentioned — [BenchLM](https://benchlm.ai/md/decision-models.md)
- Re-reports a provider (Perplexity) 11-task panel, 7,210 rows, accuracy only: Decider v1 27B 85.71%, Jev 1.13.0 84.51% — [BenchLM](https://benchlm.ai/md/decision-models.md)
- Re-reports a provider (Celeris) Brier score where failed requests were scored as uniform — [BenchLM](https://benchlm.ai/md/decision-models.md)
- ECE and log-loss are not mentioned on the page — [BenchLM](https://benchlm.ai/md/decision-models.md)

**arXiv 2610.03935, "General Decision Models: Benchmarking and Insights Beyond Jev" (Fudan, Shanghai Innovation Institute et al., v2 2026-10-12) (C: authors also propose their own SII-Decision models)**
- JEVal: 11,257 instances, 36 datasets, 10 domains, bilingual, 25 configurations; evaluates generative GPT-6-Luna via API without reasoning, not the Decisions API; no gemini-decision-1 — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Metrics: accuracy over 10,938 choice and noul instances (invalid counts as wrong); ECE with ten equal-width bins on the returned option only (top-label); Brier_raw = multiclass sum of squared errors against one-hot, averaged over valid instances. No log-loss, perplexity or AUROC — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Results (ACC / ECE / Brier_raw): Jev 78.38 / 0.0532 / 0.287; GPT-6-Luna 80.93 / 0.1159 / 0.297; SII-Decision-27B 79.24 / 0.0149 / 0.279 — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Distribution test: Jev "compresses the distribution toward its top choice", assigning the true mode 89.35% of the mass where the true distribution has 35.60% — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)

**arXiv 2610.38448, medical MCQ benchmark (Freyer, Glauert, Hofmann, Ostermann, Gilbert, Kather; 2026-10-28) (I)**
- 13 decision models and 15 generative configurations on 1,273 four-option MedQA questions. Metrics: accuracy (decision models 67.71–89.08%, generative 78.32–96.86%); error rate among answers with probability >=0.90 (1.71–12.77%); answer agreement over three runs (92.30–100%); median request duration; cost per 1,000 questions — [arXiv 2610.38448](https://arxiv.org/abs/2610.38448)
- UNVERIFIED (search snippet, full text not readable): GPT-6 Luna Decisions bin [0.9, 1.0] had 979 items, 97.34% accuracy, mean probability 0.991 — [arXiv 2610.38448](https://arxiv.org/pdf/2610.38448)

**arXiv 2610.29217, "When Multiple Choices Are Correct" (Rushab Munot, independent researcher, 2026-10-21) (I)**
- Jev, Liquid d1, GPT-6 Luna Decisions on MetaTool (4,287 queries), HotpotQA (7,405 lists), ECtHR (1,000 cases); 30,457 requests per model — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- Metrics: Gap (probability of highest minus lowest correct choice); Ranked (all correct above all distractors); Below 1/n (a correct choice under the uniform share); exact set accuracy; ECE in ten equal-width bins reported with and without the 0–0.1 bin; confidence defined as the highest probability in a list. No log-loss — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- Results: Ranked on MetaTool Jev 73%, Liquid d1 70%, GPT-6 Luna 52%; identical-copy gap Jev 17–26 pts vs GPT-6 Luna 51–79 pts; single-correct ECE on MetaTool Jev 8%, GPT-6 Luna 14% — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- GPT-6 Luna Decisions refused 19,724 of 168,322 lists and yes/no questions (11.7%), with no probabilities returned; Jev and Liquid d1 refused none — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- Jev and GPT-6 Luna return probabilities with two decimals; Liquid d1 full precision — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)

**arXiv 2610.28522, DecisionPivot (StartLux-affiliated, 2026-10-20) (C: authors compare their own models)**
- 40 decision models incl. hosted jev-1.13.0; 40,033 items; no gpt-6-luna Decisions or gemini-decision-1 — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1)
- Metrics: item accuracy, pair accuracy (all members of a contrast group right), pair direction (a ranking metric), "automation at 5%" (coverage of the confidence-ranked prefix with error <=5%), accuracy and share at top probability >=0.90, calibration error over 15 bins, chance-corrected reference score, prediction change under option reorder. Uniform guessing baseline: 16.1% core pair accuracy. No Brier or NLL — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1)

**arXiv 2611.32368, "Decision Models: An Introduction and Capability Evaluation" (Beihang, v2 2026-12-04) (I)**
- JEV 1.14.0 vs generative gpt-6-sol and local models, 1,000 cases in nine suites. Metrics: discrete accuracy, rule-score MAE on a 0–3 scale (the only ordinal metric found), bootstrap intervals, latency P50/P95/max. No calibration metrics. JEV 1.14.0 94.2% overall, P50 0.286 s — [arXiv 2611.32368](https://arxiv.org/html/2611.32368v2)

**arXiv 2611.33307, multilingual calibration (NTU, NUS, VinUniversity, 2026-11-24) (I, open-weight models only)**
- 25 open-weight Decision Index models, none of the three target hosted models. Metrics: accuracy, over-confidence (mean confidence − accuracy), ECE with 15 equal-width bins, AUROC, accepted-accuracy and coverage at a threshold set for 95% accuracy, per-language temperature scaling. No Brier, NLL or perplexity — [arXiv 2611.33307](https://arxiv.org/html/2611.33307v1)

**Amplitude blog, Vinay Goel and Ram Soma, 2026-09-28 (I for Jev, but promotes Amplitude's product)**
- Synthetic analytics benchmark: 64 charts, 190 series, 24 with injected changes; Jev 1.13 vs generative Luna, DeepSeek V4.1 Flash, GLM-5.3 Flash, Sol. Metrics: precision, recall, cost per 1,000 charts, median latency. Jev 1.13: precision 55.8%, recall 100%, $0.06 per 1,000 charts, 0.14 s — [Amplitude](https://amplitude.com/blog/jev-analysis)
- Re-reports three small third-party Jev tests: AY Automate (791 labeled decisions, cascade gated at 0.80); jevbench.xyz (91.7% on a 60-case tool-call set, range 62.6–95.4% across runs); a 77-case BANKING77 pilot with mean confidence 87.4% vs accuracy 75.3% — [Amplitude](https://amplitude.com/blog/jev-analysis)

**Towards AI post on SNLI with five annotators — UNVERIFIED (page returned 403; search snippets only)**
- 300 SNLI test pairs, each with five annotator labels; 0.9 threshold on the top probability of Gemini Decisions, OpenAI Decisions and Jev; compares the error "promised" by the stated probabilities with error counted as the share of annotators choosing another label: all three implied under 5%, observed 17–37% — [Towards AI](https://pub.towardsai.net/at-a-0-9-threshold-three-decision-apis-implied-under-5-error-five-annotators-said-17-37-70a55bf1abf0)
- Snippet figures: Gemini promised 4.7%, wrong 17.1% vs five annotators and 8.7% vs majority label; OpenAI promised 1.8%, wrong 36.7% and 30.1%; Jev promised at most 1.7%, wrong 17.4% — [Towards AI](https://pub.towardsai.net/at-a-0-9-threshold-three-decision-apis-implied-under-5-error-five-annotators-said-17-37-70a55bf1abf0)

**DataCamp blog (news explainer, Tom Farnschläder, 2026-11-12) (M for measurements: re-reports Google only)**
- Re-reports Google's table: top-1 ECE over 7 shared evals Gemini Decision 1 0.0250, Jev 1.14 0.0494, GPT-6 Luna 0.0721; JevBench public split accuracy 92.2 / 90.0 / 90.9; Amazon ESCI macro-F1 58.7 / 56.7 / 54.7; total cost $0.88 / $0.68 / $0.93 — [DataCamp blog](https://www.datacamp.com/blog/gemini-decision-1)
- Author's comment that most of Gemini's leads over Jev are "1–2 points, which is close to noise" — [DataCamp blog](https://www.datacamp.com/blog/gemini-decision-1)

### Inferences
- Head-to-head independent evidence covering all three target APIs is one 107-case blog post plus one unverified 300-case post. Everything else covers one or two of them, often the generative Luna instead of the Decisions endpoint.
- Several "independent" academic benchmarks are written by teams that also ship a competing decision model (SII-Decision, StartLux); their Jev numbers are third-party but not disinterested.

### Gaps
- No evaluation published by Arize/Phoenix, LangSmith, Braintrust or Patronus was found in searches; I did not search each vendor's site directly, so absence is not confirmed.
- No Hacker News or Reddit thread with measurements was found (one search only).
- GitHub: only an aggregator listing for `Hanno-Labs/decision-bench` ("open benchmark runtime for document-grounded decision models") surfaced; the repo was not opened, its metrics are unknown — [ecosyste.ms listing](https://awesome.ecosyste.ms/projects/github.com%2FHanno-Labs%2Fdecision-bench)
- A second Towards AI post on score rounding in the OpenAI Decisions API (rounded score can land on a level given 0% probability) is member-only and was not read — [Towards AI](https://pub.towardsai.net/how-to-read-openais-new-decisions-api-score-rounding-it-can-pick-a-level-the-model-gave-0-e836b9fb3c5b?gi=a8673436a5d1)
- Artificial Analysis scores for Jev and Gemini Decision 1, index weights and sample sizes were not retrieved.
- Full text of arXiv 2610.38448 could not be read (PDF binary, no HTML version); its per-model table and metric definitions are unknown.

## 3. Which metrics does each source report?

### Takeaway
Accuracy, latency and cost are near-universal; top-label ECE is the standard calibration number; AUROC and high-confidence error rates are the common confidence checks. Brier appears in three places, F1 and ordinal metrics once each, and log-loss / NLL / perplexity in none.

### Cited Findings
Matrix (Y = reported; blank = not reported; sources as cited in sections 1 and 2):

| Source | Acc | F1 / P-R | ECE | Reliability bins | Brier | AUROC | Threshold / selective | Exact 0/1 share | Log-loss / PPL | Ordinal | Ranking | Latency | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Anthus article | Y | | Y | Y (bands) | | Y | Y (wrong at >=95%, >=99% band) | | | | | | Y (probe) |
| Hard-Decisions | Y | | Y | Y | | Y | Y (wrong at >=95/99%) | distinct-value count | | | | Y | Y (per M correct) |
| Classmethod | Y (counts) | FP count | | histogram | | | Y (sweep 0.5–0.95) | Y | | | | Y | Y |
| DataCamp tutorial | Y | | Y | | | | Y (0.90: coverage + acc) | distinct-value count (baseline) | | | | Y | Y |
| KDnuggets | | | | | | | | | | | | Y | Y |
| Artificial Analysis | Y | | | Y | Y (top-label) | | | | | | | Y | Y |
| arXiv 2610.03935 | Y | | Y (10 bins, top-label) | | Y (multiclass) | | | | | | | Y | |
| arXiv 2610.38448 | Y | | | Y (unverified) | | | Y (error at >=0.90) | | | | | Y | Y |
| arXiv 2610.29217 | set acc | | Y (10 bins) | | | | Y (best thresholds) | | | | Y (Ranked) | | |
| arXiv 2610.28522 | Y | | Y (15 bins) | | | partial | Y (automation at 5%, acc at 0.90) | share >=0.99 | | | Y (pair direction) | | |
| arXiv 2611.32368 | Y | | | | | | | | | Y (MAE 0–3) | | Y | |
| arXiv 2611.33307 | Y | | Y (15 bins) | | | Y | Y (95% target) | | | | | | |
| Amplitude | | Y (P, R) | | | | | | | | | | Y | Y |
| Towards AI (unverified) | | | | | | | Y (promised vs observed error) | | | | | | |

- F1 appears only in Google's vendor table as re-reported (Amazon ESCI macro-F1) — [DataCamp blog](https://www.datacamp.com/blog/gemini-decision-1)
- Cost normalisations seen: per million decisions and per million correct decisions — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/); per 1M tasks — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions); per 1,000 requests — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Additional non-standard metrics: answer flip rate on repeat — [Anthus](https://anth.us/articles/openai-decisions-api-preview/); symmetry under rewording — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions); refusal rate — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)

### Inferences
- ECE definitions are not uniform (10 vs 15 bins, some unspecified, all top-label), so ECE values across sources are not directly comparable.
- No source reports a full risk-coverage curve or AURC; selective prediction is reported as single operating points or short threshold tables.

### Gaps
- Bin counts for ECE in the Anthus, Hard-Decisions and DataCamp tutorial pages were not stated in what I retrieved.

## 4. How is "confidence" evaluated, and is over-confidence (exact 0 or 1) reported for gpt-6-luna?

### Takeaway
Confidence is almost always taken as the top-option probability and judged by top-label ECE, AUROC against correctness, and error rates above a threshold. Yes: one independent source counts exact 0/1 probabilities for the OpenAI Decisions API (83 of 106), and Hard-Decisions reports severe over-confidence for it; one academic paper on a different task shows the opposite picture at the high-confidence bin (unverified).

### Cited Findings
- OpenAI Decisions API returned probabilities of exactly 0 or 1 in 83 of 106 semantic-match cases; Gemini Decision 1 and Jev in 0 — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/)
- Decisions API on ProofWriter: mean confidence 88.2% at 54.0% accuracy (ECE 0.347), 87.4% at 56.3% (ECE 0.312); AUROC 0.572 and 0.622 — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Decisions API probabilities are rounded to two decimals, giving 51–64 distinct confidence values — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/); two-decimal rounding for both Jev and GPT-6 Luna Decisions confirmed independently — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- Generative Luna via logprobs: >=99% stated on 2,672 of 3,600 answers, 68% correct; returned alternatives cover 99.8% of probability mass, so the author attributes it to over-confidence rather than hidden mass — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- Generative GPT-6-Luna top-label ECE 0.1159 vs Jev 0.0532 on JEVal — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Google's own table (re-reported) puts GPT-6 Luna top-1 ECE at 0.0721 vs Jev 1.14 0.0494 and Gemini Decision 1 0.0250 — [DataCamp blog](https://www.datacamp.com/blog/gemini-decision-1)
- Counter-evidence, UNVERIFIED: on MedQA, GPT-6 Luna Decisions' [0.9, 1.0] bin had 97.34% accuracy at mean probability 0.991 (979 items) — [arXiv 2610.38448](https://arxiv.org/pdf/2610.38448)
- Jev is also reported over-confident in places: 87.4% mean confidence vs 75.3% accuracy on a 77-case BANKING77 pilot — [Amplitude](https://amplitude.com/blog/jev-analysis); compresses mass onto its top choice on distribution-estimation items — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Gemini yes/no probabilities are bounded to 0.01–0.99 — [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)
- API chat models report a top probability >=0.99 in 63–93% of responses, and the authors caution against comparing their stated probabilities with decision models' — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1)
- Confidence definition varies: one paper uses the max list probability and notes this differs from Jev's own `confidence` field — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)

### Inferences
- With two-decimal rounding, exact 0.00 and 1.00 outputs from gpt-6-luna (and potentially Jev) make an unclipped log-loss infinite on any confident error; Gemini's 0.01–0.99 bound caps its per-item yes/no log-loss at ln(100) ≈ 4.6. Any log-loss or perplexity comparison across these three therefore depends heavily on the clipping epsilon. This is my inference; no source states it.
- gpt-6-luna over-confidence appears task-dependent: severe on deep-reasoning and document-reconciliation items, mild or absent in the high-confidence bin on MedQA (unverified) and moderate in Google's own table.

### Gaps
- No source reports the share of exact 0/1 probabilities for gpt-6-luna on a large sample; the only count is 83 of 106 on one author-built set.
- No source reports whether Jev ever returns exact 0.00 or 1.00 at scale (0 of 106 in Classmethod).

## 5. Did anyone use perplexity, normalised log-loss (log-loss / ln n), or a uniform-guess baseline?

### Takeaway
No independent source found reports log-loss, NLL, perplexity, or log-loss divided by ln(n_options). Uniform or chance references do appear, but only for accuracy-type or allocation metrics, never as the reference for a proper scoring rule.

### Cited Findings
- Anthus article: no Brier, log-loss, NLL, perplexity or uniform-guess baseline — [Anthus](https://anth.us/articles/openai-decisions-api-preview/)
- JEVal paper: log-loss/NLL, perplexity and AUROC not reported — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- DecisionPivot: no NLL; "Perplexity" appears only as a model/vendor name — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1)
- Multilingual calibration paper: no Brier, NLL or perplexity — [arXiv 2611.33307](https://arxiv.org/html/2611.33307v1)
- Munot paper: no log-loss; uses uniform 1/n as a per-option reference ("Below 1/n") — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- BenchLM page: ECE and log-loss not mentioned; "Perplexity" there is the vendor of the Decider model — [BenchLM](https://benchlm.ai/md/decision-models.md)
- Chance references in use: best constant guess for accuracy — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/); AUROC 0.5 — [Anthus](https://anth.us/articles/openai-decisions-api-preview/); uniform-guess pair accuracy 16.1% and chance-corrected reference score — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1); "scaled above chance" Symmetry Score — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions); "chance-adjusted skill points" for Decision Index and failed requests scored as uniform in a provider Brier — [BenchLM](https://benchlm.ai/md/decision-models.md)
- The nearest thing to log-likelihood is a training objective, not an evaluation metric: UNVERIFIED search snippet says the Lev-3B paper defines a decision loss as a log-likelihood averaged over questions within a request and then across requests — [arXiv 2610.38915](https://arxiv.org/pdf/2610.38915)

### Inferences
- A perplexity or ln(n)-normalised log-loss metric with a uniform baseline would be new relative to the independent literature surveyed here. Searches for "perplexity" are polluted by Perplexity (the company) shipping a decision model, so absence is likely real but hard to prove.
- Artificial Analysis's Decision Score (accuracy minus top-label Brier) is the closest existing single-number that mixes accuracy with a probability-quality term.

### Gaps
- Papers not fully read (2610.38448, 2611.05553, 2610.38915, tail sections of 2610.03935 and 2610.28522) could contain log-loss in appendices.

## 6. Recurring criticisms of the metrics used so far

### Takeaway
The criticisms voiced by the sources themselves cluster around small or synthetic samples, single runs, vendor-chosen suites, top-label-only calibration, coarse or saturated probabilities, labels that hide human disagreement, and item accuracy hiding inconsistency.

### Cited Findings
- Small, single-task, single-run samples: "one task, one dataset, and a small number of runs" — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api); 107 author-built cases, one run, threshold 0.8 chosen by the author — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/); cited Jev studies are a few dozen to a few hundred cases — [Amplitude](https://amplitude.com/blog/jev-analysis)
- Synthetic data that may be in training sets and may not transfer — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/); [Amplitude](https://amplitude.com/blog/jev-analysis)
- Vendor-reported calibration not reproduced; individual scores unpublished — [eesel](https://www.eesel.ai/blog/gemini-decisions-api); [innFactory](https://innfactory.ai/en/ai-models/google-gemini-decision-1/); leads of 1–2 points are "close to noise" — [DataCamp blog](https://www.datacamp.com/blog/gemini-decision-1)
- ECE covers only the returned option (top-label), so it says nothing about the rest of the distribution — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2); fixed-bin ECE with noisy cells — [arXiv 2611.33307](https://arxiv.org/html/2611.33307v1); ECE changes a lot depending on whether the 0–0.1 bin is included (e.g. Jev 3% vs 9%) — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- A probability threshold does not recover the set of correct options when several are correct; correct options often fall below 1/n — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1)
- Choice probabilities always sum to 1 even when no option fits, so confidence is not an in-scope signal — [eesel](https://www.eesel.ai/blog/gemini-decisions-api); [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)
- Saturated or coarse probabilities reduce usable signal: exact 0/1 values make hesitant cases hard to identify — [DevelopersIO](https://dev.classmethod.jp/en/articles/gemini-decision-1-cross-match/); two-decimal rounding leaves 51–64 distinct values — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- Refusals are excluded from calibration charts or yield no probabilities, which biases comparisons: declined answers excluded — [Artificial Analysis](https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions); 11.7% refusals for GPT-6 Luna Decisions — [arXiv 2610.29217](https://arxiv.org/html/2610.29217v1); invalid counted as wrong for accuracy but dropped for ECE/Brier — [arXiv 2610.03935](https://arxiv.org/html/2610.03935v2)
- Item accuracy hides inconsistency across contrast groups, rewordings and option order; superficial cues inflate scores — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1)
- Selective-coverage numbers are retrospective and need independent calibration data before deployment — [arXiv 2610.28522](https://arxiv.org/html/2610.28522v1); thresholds should be chosen on labeled examples of one's own traffic — [DataCamp tutorial](https://www.datacamp.com/tutorial/gemini-decisions-api)
- Gold labels overstate certainty: against five-annotator label distributions the observed error is several times the implied error (UNVERIFIED, snippet only) — [Towards AI](https://pub.towardsai.net/at-a-0-9-threshold-three-decision-apis-implied-under-5-error-five-annotators-said-17-37-70a55bf1abf0)
- Latency includes network time and is not comparable across hosted and local models — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/); [KDnuggets](https://www.kdnuggets.com/introducing-gemini-decision-1-a-model-that-picks-answers-instead-of-writing-them)
- Composite indices have undefined or post-hoc formulas: JevBench composite formulas not given and a headline option "chosen after the method owner saw the results" — [BenchLM](https://benchlm.ai/md/decision-models.md)
- Endpoint mismatch: the same model name scored 8.7–10.1 points lower through the Decisions API than through chat, so generative-Luna results cannot stand in for the Decisions API — [Hard-Decisions](https://hard-decisions.anth.us/openai-decisions-api-preview/)
- A confidence score alone does not establish trustworthiness under drift or manipulated inputs (Omdia analyst, via InfoWorld) — [i-SCOOP](https://www.i-scoop.eu/gemini-decisions-api/)

### Inferences
- No source criticises the absence of a proper scoring rule over the full distribution explicitly; the top-label-ECE limitation noted by the JEVal authors is the closest. This is the opening a log-loss / perplexity metric with a uniform baseline would address.
- Benchmark authorship is itself a recurring weakness: Anthus (possible tie to Jev), SII and StartLux (own models), Amplitude and eesel (own products).

### Gaps
- I found no source that explicitly criticises ECE for rewarding a constant-confidence predictor, or discusses sharpness vs calibration, in the context of these three models.
- Vendor names and model versions beyond my training data (all three products) could not be cross-checked against prior knowledge; everything here rests on the fetched pages.
