# Vendor-published evaluations of decision models (TypeSafe Jev, OpenAI Decisions API / gpt-6-luna, Google Gemini Decision 1) — state as of 2026-12-07

Scope note: "primary" = fetched from the vendor's own domain. Anything else is labelled third-party. Page fetches were summarized by a fetch tool; the Google benchmark table was read directly from the image in Google's launch post.

## 1. Which vendor sources report evaluation results (URLs, dates)?

### Takeaway
Only Google publishes a cross-vendor benchmark table for a decision model (one image in its Nov 11, 2026 launch post, with a one-line methodology footnote). TypeSafe publishes no benchmark table by stated policy, only small worked-example cookbooks and cost/latency "workflow evals"; OpenAI publishes only speed/cost claims and unquantified customer accuracy statements.

### Cited Findings

**Google (gemini-decision-1)**
- Launch post "Gemini Decisions API: Fast, calibrated multimodal decisions", published Nov 11, 2026, authors Min Choi (PM, Google DeepMind) and Felix Yu (Principal Scientist, Google DeepMind). Text claim: Gemini Decision 1 "leads across the suite, with the lowest calibration error" on benchmarks spanning agent routing, reasoning, ranking and multimodal understanding. Numbers exist only inside an image; no methodology page or model card is linked. — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)
- The benchmark image (read directly) is the only numeric evaluation artifact. Columns: Gemini Decision 1 (Decisions API), TypeSafe Jev 1.14, GPT-6 Luna (OpenAI Decisions API), Gemini 3.5 Flash-Lite (Interactions API, minimal). Full table reproduced in section 2. — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- Decisions API guide: says the API "returns calibrated probabilities"; reports no evaluation metrics, datasets, sample sizes or model comparisons; advises "Set thresholds using labeled examples from your own traffic." — [Google AI Studio docs](https://aistudio.google.com/docs/decisions-api)
- Model page: "returns calibrated outcome probabilities with zero output tokens"; yes/no returns "a calibrated probability from 0.01 to 0.99"; no benchmarks, no latency figures; "Latest model update: November 2026". — [Gemini Decision 1 model page](https://aistudio.google.com/docs/models/gemini-decision-1)

**OpenAI (Decisions API, gpt-6-luna)**
- GA launch post "Build more responsive apps with the Decisions API", Oct 22, 2026. Contains no benchmark table, no named benchmark or public dataset, and no ECE/Brier/log-loss/F1/AUROC. Claims: "up to 10x faster than GPT‑6 Luna through the Responses API"; customer quotes: Box "~5x faster route selection on 30 certificate of insurance cases" with the same accuracy as the Responses API (no number); Datadog "40x faster p95 with comparable accuracy" vs frontier models; Ramp "4x faster and 30% cheaper"; Sierra "under 280 ms p95, about 3× faster and 90% lower cost per call"; Speak "from 1.4s to 0.13s". — [OpenAI](https://openai.com/index/decisions-api/)
- Decisions guide: no calibration claim, no evaluation metrics, no datasets; only "about 10x faster than the Responses API" with no methodology; pricing "$0.10 per 1M tokens" uncached input, output tokens not charged; advises "Use labeled examples from your application to set thresholds". — [OpenAI Decisions guide](https://developers.openai.com/api/docs/guides/decisions)
- gpt-6-luna model page: no benchmarks, no calibration claims, no latency figures, and its endpoint table does not list a decisions endpoint. — [OpenAI model page](https://developers.openai.com/api/docs/models/gpt-6-luna)
- Public-beta announcement thread exists on the OpenAI community forum (beta; date per task brief Oct 6, 2026); accuracy discussion there is from community members, not OpenAI. — [OpenAI Developer Community](https://community.openai.com/t/decisions-api-is-now-available-in-public-beta/1403877)

**TypeSafe (Jev, System One)**
- Policy post "Lies, Damned Lies, and Benchmarks" (header date Sep 11, 2026): "no standard benchmark table in our model releases"; will publish "our evolving internal evals as our current best guesses" with caveats; "New evals will be dated snapshots and immediately retired once posted rather than hill-climbed." No metrics for Jev in the post. — [TypeSafe blog](https://typesafe.ai/blog/antibenchmaxxing)
- Launch post "Introducing System One Models & Jev" (header date Sep 15, 2026): reports cost/latency only. "193.6x faster, 444.6x cheaper on our home page", tied to "workflow evals" (four workflows; reference answer = average of GPT-6 Astra and Fable 5.1), which it expects "are on the higher end of real world gains"; "40x-200x faster"; Jev latency 70 ms–500 ms vs LLMs 3–329 s; input $0.042/MTok. No accuracy, calibration, ECE, Brier, log-loss or sample sizes in the page text. Describes confidence as "Calibrated: higher confidence means higher accuracy" without measurement. The "0%" hallucination figure is stated as non-empirical: "Schema matching is guaranteed, thus we can confidently add 0% into the plots." Lists "How does Jev perform against public benchmarks?" as an FAQ question with no answer in the extracted text. — [TypeSafe blog](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- Home page: "193.6x Faster, 444.6x Cheaper" with footnote "*based on workflows for System One tasks"; chart labels "TypeSafe AI, Cost $0.000081, Completed in 0.114s" vs "LLMs, Cost $0.013880, Completed in 8.566s"; "238x Lower input price than Claude Fable 5.1"; "Jev returns typed decisions with calibrated probabilities". No accuracy or calibration metrics. — [typesafe.ai](https://typesafe.ai)
- Jev 1.14 post (header date Oct 14, 2026): has a "Measuring Intelligence" section promising an internal intelligence measurement with caveats ("our best guess", may be "biased towards our models", open-weight models only), but no table or numbers were present in the extracted page text. — [TypeSafe blog](https://typesafe.ai/blog/jev-1-14)
- Docs with no evaluation numbers: Models page ("trained with RLCD to return calibrated decisions", $42 per Btok), model changelog (Jev 1.14, Oct 14, 2026: "Better multilingual support", no metrics), Model jaggedness (qualitative failure modes; "Jev's score levels are weak in numerical calibration"), AI primer, Confidence page. — [Models](https://docs.typesafe.ai/models.md); [Changelog](https://docs.typesafe.ai/changelog.md); [Model jaggedness](https://docs.typesafe.ai/model-jaggedness.md); [AI primer](https://docs.typesafe.ai/introduction/machine-learning-primer.md); [Confidence](https://docs.typesafe.ai/confidence.md)
- Cookbooks with small worked-example results (all jev-1.14.0; details in sections 2 and 4): SEC-filing classification by confidence, CLERC re-ranking, tip-of-the-tongue film retrieval, OCR invoice check. — [Classification using confidence](https://docs.typesafe.ai/cookbooks/classification_using_confidence.md); [Re-ranking](https://docs.typesafe.ai/cookbooks/rerank_typesafe.md); [Infinite cardinality choice](https://docs.typesafe.ai/cookbooks/infinite_cardinality_choice.md); [OCR confidence](https://docs.typesafe.ai/cookbooks/ocr_confidence_bounding_boxes.md)

### Inferences
- Google's "nearly 5x cheaper ... than Gemini 3.5 Flash-Lite" matches the image's cost row ($4.14 / $0.88 ≈ 4.7).
- TypeSafe's absence of a benchmark table is deliberate (stated policy), not an omission.
- TypeSafe's home-page chart values imply ~75x time and ~171x cost ratios (8.566/0.114; 0.013880/0.000081), which do not equal the 193.6x / 444.6x headline; the page does not reconcile them (possibly the chart shows one workflow and the headline another aggregate).

### Gaps
- No formal model card or system card was found for any of the three decision models. Google's launch post links none; the OpenAI gpt-6-luna page does not mention Decisions.
- The TypeSafe launch and 1.14 posts reference plots (Pareto frontier, "Measuring Intelligence") whose data was not in the extracted text; the images were not inspected, so numbers inside them may exist and are unrecorded here.
- Not fetched: TypeSafe cookbooks flagged as possibly containing evaluation (self-consistency choice/noul, LangChain safety gate, parallel questions cost/latency, content-audit demo), OpenAI cookbook entries, OpenAI changelog, the OpenAI "decisions-voice" guide.
- Page-metadata dates on typesafe.ai blog posts ("Dec 4, 2026") conflict with the header dates quoted above; header dates were used.
- An arXiv paper, "Evaluating and Benchmarking the System One Model Jev" (arXiv 2609.37647, v1 Sep 29, 2026, Deußer, Ramamurthy, Sparrenberg, Sifa), evaluates Jev on 37 datasets, but the abstract page lists no affiliations, so it could not be confirmed as a vendor source and is treated as third-party. — [arXiv](https://arxiv.org/abs/2609.37647)

## 2. Exactly which metrics appear, per vendor?

### Takeaway
Google reports Top-1 Accuracy (one benchmark in Macro-F1), a single aggregate "Top-1 ECE", total price, and latency. OpenAI reports only latency/speed multiples and price. TypeSafe reports cost, latency, top-N hit rates and accuracy-by-confidence-band counts in cookbooks. No vendor reports log-loss, NLL, cross-entropy, perplexity, Brier score, AUROC/AUPRC, reliability curves, risk-coverage curves, MAE, quadratic weighted kappa, NDCG or MRR.

### Cited Findings

**Google — full benchmark table (transcribed from the launch-post image)**

| Group | Benchmark (qualifier) | Gemini Decision 1 (Decisions API) | TypeSafe Jev 1.14 | GPT-6 Luna (OpenAI Decisions API) | Gemini 3.5 Flash-Lite (Interactions API, minimal) |
|---|---|---|---|---|---|
| Key benchmarks | JevBench (Public split) | 92.2% | 90.0% | 90.9% | 86.6% |
| | Amazon ESCI (Macro-F1) | 58.7% | 56.7% | 54.7% | 47.2% |
| | New Yorker Caption (Text-only) | 79.7% | 72.0% | 68.4% | 73.7% |
| | Mind2Web Multimodal | 86.2% | 86.8% | 81.8% | 78.0% |
| | PubMedQA | 79.8% | 78.2% | 74.4% | 77.6% |
| | Global-MMLU-Lite (Non-English) | 86.0% | 85.0% | 79.6% | 78.8% |
| | When2Call | 79.9% | 82.0% | 70.4% | 60.9% |
| | MMAU | 71.8% | — | — | 67.7% |
| | Video-MME (No subtitles) | 69.1% | — | — | 63.3% |
| Calibration | Top-1 ECE (7 shared evals, lower is better) | 0.0250 | 0.0494 | 0.0721 | 0.2104 |
| Cost | Total price (7 shared evals) | $0.88 | $0.68 | $0.93 | $4.14 |

- Image footnote, verbatim: "Refusals, safety blocks, and requests a model could not accept are scored as incorrect; every score uses the full benchmark as the denominator. Scores are Top-1 Accuracy unless otherwise noted." — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- Latency (text): "150-250 ms end-to-end latency", median model compute "50-100 ms"; latency "nearly flat from 1 to 100 questions per request" for contexts "up to 16K tokens". Price $0.10 per 1M input tokens. — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)
- Metric checklist for Google: accuracy YES (Top-1); F1 YES (Macro-F1, ESCI only); ECE YES (one aggregate number per model); cost YES; latency YES. Precision/recall, log-loss/NLL/perplexity, Brier, reliability curves, AUROC/AUPRC, selective prediction, ordinal metrics, ranking metrics: not found in the launch post, guide or model page. — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/); [docs](https://aistudio.google.com/docs/decisions-api); [model page](https://aistudio.google.com/docs/models/gemini-decision-1)

**OpenAI**
- Metrics present: speed multiple ("up to 10x faster"), customer p95 latency (Sierra "under 280 ms p95"; Datadog "40x faster p95"), cost ($0.10/M input, $0.01/M cached, no output charge). Accuracy appears only as unquantified customer statements ("comparable accuracy", same accuracy). — [OpenAI](https://openai.com/index/decisions-api/)
- Accuracy numbers, F1, precision/recall, log-loss/perplexity, Brier, ECE, calibration curves, AUROC, selective prediction, ordinal, ranking metrics: not found in the launch post, Decisions guide or model page. — [OpenAI](https://openai.com/index/decisions-api/); [guide](https://developers.openai.com/api/docs/guides/decisions); [model page](https://developers.openai.com/api/docs/models/gpt-6-luna)

**TypeSafe**
- Cost and latency multiples (193.6x faster, 444.6x cheaper; 70–500 ms). — [TypeSafe launch post](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- Accuracy plus selective-prediction-style split (cookbook, 60 SEC 10-K filings, cutoff confidence ≥ 0.9): forced accuracy 42/60 (70%); 28 "sure" filings 26/28 (93%); 32 "unsure" 16/32 (50%) at group level, 25/32 (78%) when backed off to division; 51/60 (85%) useful answers overall. — [Classification using confidence](https://docs.typesafe.ai/cookbooks/classification_using_confidence.md)
- Top-N hit rate for re-ranking (40 CLERC queries, BM25 top-30 shortlist then one Noul per pair, 1,200 calls): top-1 5% → 30%, top-5 15% → 57%, top-10 38% → 65%. NDCG, MRR, latency, cost not reported. — [Re-ranking cookbook](https://docs.typesafe.ai/cookbooks/rerank_typesafe.md)
- Hit rates plus a binned accuracy-by-probability table (100 tip-of-the-tongue requests over 5,000 films): right film first 33% (embeddings) / 73% (no re-read) / 78% (all three steps); top-3 34% / 76% / 82%. Binned right/total by top-answer probability — Choice: under 0.5 9/30; 0.5–0.8 21/22; 0.8–0.95 18/18; ≥0.95 30/30. Long-plot Noul: under 0.5 30/49; 0.5–0.8 33/40; 0.8–0.95 11/11; ≥0.95 0/0. — [Infinite cardinality choice cookbook](https://docs.typesafe.ai/cookbooks/infinite_cardinality_choice.md)
- Flag-rate example (2 invoice photos, 15 fields, 3 planted misreads, threshold 0.25): 3/3 misreads flagged, 12/12 correct values passed; no precision/recall stated as such. — [OCR confidence cookbook](https://docs.typesafe.ai/cookbooks/ocr_confidence_bounding_boxes.md)
- Log-loss/perplexity, Brier, ECE, reliability curves, AUROC, ordinal metrics, NDCG/MRR: not found on any TypeSafe page reviewed. — [Confidence](https://docs.typesafe.ai/confidence.md); [AI primer](https://docs.typesafe.ai/introduction/machine-learning-primer.md); [launch post](https://typesafe.ai/blog/introducing-system-one-models-and-jev)

### Inferences
- The TypeSafe film-retrieval band table is the closest thing any vendor shows to a reliability diagram, but it is 4 bins on n=100 with no summary statistic.
- Google's benchmark suite contains no score/rubric (ordinal) benchmark with an ordinal metric and no yes/no-probability metric; every row is scored on the top answer, so the published evidence says nothing about the quality of the full distributions.

### Gaps
- Per-benchmark ECE is not published by Google; only the 7-eval aggregate.
- Whether Google's ESCI Macro-F1 is over the 4 ESCI labels or a binarized variant is not stated.

## 3. How is "confidence" defined, and is its calibration evaluated?

### Takeaway
The three vendors define `confidence` differently: TypeSafe uses a normalized statistic of the distribution (not a probability of correctness), Google defines it as the top outcome's probability, and OpenAI returns a `confidence` field without defining it. Only Google publishes a calibration number (Top-1 ECE); TypeSafe and Google both assert "calibrated" in prose, OpenAI makes no calibration claim.

### Cited Findings
- TypeSafe Choice confidence: `(max(probabilities) - 1/n) / (1 - 1/n)`; "It is 1 when all the probability is on one outcome and 0 when the probability is spread evenly"; "`confidence` is a statistic computed from the probability distribution the answer already gives you." With 2, 3 and 10 options, top probabilities of 0.75, 0.67 and 0.55 each give confidence 0.5. — [TypeSafe Confidence](https://docs.typesafe.ai/confidence.md)
- TypeSafe Score confidence: `max(0, 1 - sum_i p_i*|i - m| / MAD_unif)` with `MAD_unif = (1/n) * sum_i |i - (n-1)/2|` (mean absolute deviation around the answer, normalized by that of a uniform distribution). — [TypeSafe Confidence](https://docs.typesafe.ai/confidence.md)
- TypeSafe Noul: no `confidence` is returned; the docs offer the optional derived measure `|2p - 1|`, and suggest starting thresholds 0.7 / 0.3. Alternative Choice measures offered: top probability p_max and top-to-second ratio p_max / p_second. — [TypeSafe Confidence](https://docs.typesafe.ai/confidence.md)
- TypeSafe calibration definition (prose only): "Higher probability should correspond to a greater chance that the answer is correct"; outcomes given 0.2 / 0.8 / 1.0 should occur about 20% / 80% / 100% of the time; rates "describe groups of predictions, not a guarantee about any single answer." RLCD trains models to return "decisions and calibrated probabilities." No measurement given. — [TypeSafe AI primer](https://docs.typesafe.ai/introduction/machine-learning-primer.md)
- TypeSafe caveat: "Jev's score levels are weak in numerical calibration." — [Model jaggedness](https://docs.typesafe.ai/model-jaggedness.md)
- TypeSafe threshold guidance: "The correct threshold values depend on your domain and the performance of the model for your use case. Start with conservative thresholds, test with your own data". — [TypeSafe Confidence](https://docs.typesafe.ai/confidence.md)
- Google confidence: "Estimated probability (from 0 to 1) that the top answer is right"; equals the top outcome's probability, or max(noul, 1 − noul) for yes/no; yes/no probabilities are bounded to 0.01–0.99; choice/score probabilities sum to 1; score top value is the probability-weighted expected level. — [Google Decisions API guide](https://aistudio.google.com/docs/decisions-api)
- Google calibration evaluation: "Top-1 ECE", "7 shared evals, lower is better": 0.0250 (Gemini Decision 1), 0.0494 (Jev 1.14), 0.0721 (GPT-6 Luna), 0.2104 (Gemini 3.5 Flash-Lite). No binning scheme, bin count, pooling/averaging rule or confidence source for the competitor models is given. — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- OpenAI: predicate `probability` is "an estimate from 0 to 1 that the condition is true"; score is "the probability-weighted average of the level indices"; "Choice and score answers return a probability distribution and a separate `confidence` field" — the field is not otherwise defined, and no calibration claim or evaluation is made. — [OpenAI Decisions guide](https://developers.openai.com/api/docs/guides/decisions)

### Inferences
- The `confidence` fields are not comparable across vendors: TypeSafe's Choice confidence is a rescaled p_max that is 0 at uniform, so it is not itself a probability of correctness; Google's is p_max. A cross-vendor calibration benchmark should therefore compute calibration from the returned probabilities (p_max / full distribution), not from the vendors' `confidence` fields.
- "Top-1 ECE" most plausibly means ECE of the top answer's probability against top-1 correctness; if Google used p_max for Jev rather than Jev's `confidence` field, that would be the fair choice, but Google does not say.
- Google clipping yes/no probabilities to [0.01, 0.99] bounds per-item log-loss at ln(100) ≈ 4.6 nats for Gemini, which matters for any log-loss/perplexity comparison where other vendors may return exact 0 or 1 (TypeSafe examples show probability 1.0).

### Gaps
- OpenAI's formula for `confidence` was not found in the guide; the API reference page was not fetched.
- No vendor publishes reliability diagrams (TypeSafe's 4-band table on n=100 is the nearest).

## 4. On what datasets and sample sizes?

### Takeaway
Google used nine named public benchmarks (seven shared across all four systems) but publishes no sample sizes. TypeSafe's published numbers come from tiny cookbook samples (n = 40, 60, 100, 15) and four unnamed-in-text "workflows". OpenAI names no dataset; the only sample size is a customer's 30 cases.

### Cited Findings
- Google datasets: JevBench (public split), Amazon ESCI, New Yorker Caption (text-only), Mind2Web Multimodal, PubMedQA, Global-MMLU-Lite (non-English), When2Call, MMAU (audio), Video-MME (no subtitles). MMAU and Video-MME have no Jev or GPT-6 Luna score, so calibration and cost are over "7 shared evals". Denominator rule: "every score uses the full benchmark as the denominator"; refusals/safety blocks/unacceptable requests count as incorrect. Sample sizes: not stated. — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- TypeSafe SEC cookbook: 60 SEC 10-K "Item 1. Business" sections (1993–2024, 700–2,200 words), labels = filer's SIC code, "filtered down to filings whose own text supports the code they carry"; 75 major groups / 10 divisions; jev-1.14.0, results recorded 2026-11-03. — [Classification using confidence](https://docs.typesafe.ai/cookbooks/classification_using_confidence.md)
- TypeSafe re-ranking cookbook: 3,565 CLERC court-opinion passages, 40 queries sampled from 170 pooled rows. — [Re-ranking cookbook](https://docs.typesafe.ai/cookbooks/rerank_typesafe.md)
- TypeSafe film cookbook: 5,000-film catalog (Wikipedia plots fetched 2026-11-07), 100 requests sampled from 709 in Microsoft's tip-of-the-tongue dataset; baseline OpenAI `text-embedding-3-small`; run November 2026. — [Infinite cardinality choice cookbook](https://docs.typesafe.ai/cookbooks/infinite_cardinality_choice.md)
- TypeSafe OCR cookbook: 2 invoice photos, 15 fields, run 2026-10-15. — [OCR confidence cookbook](https://docs.typesafe.ai/cookbooks/ocr_confidence_bounding_boxes.md)
- TypeSafe workflow evals: four published workflows, reference answer = average of GPT-6 Astra and Fable 5.1; LLM latency range cited to an external site; LLM hallucination figures from OpenRouter. Sample sizes not given. — [TypeSafe launch post](https://typesafe.ai/blog/introducing-system-one-models-and-jev)
- OpenAI: no dataset named; only "30 certificate of insurance cases" (Box customer quote). — [OpenAI](https://openai.com/index/decisions-api/)
- "DecisionBench": not found in any vendor source reviewed (searches and all fetched pages).

### Inferences
- With unknown n and no confidence intervals, several of Google's leads over Jev (e.g. 92.2 vs 90.0 on JevBench, 86.0 vs 85.0 on Global-MMLU-Lite, 86.2 vs 86.8 on Mind2Web) cannot be judged for statistical significance from the published material.
- TypeSafe's SEC example pre-filters to filings whose text supports the label, so its 70%/93% figures are not estimates of in-the-wild accuracy.

### Gaps
- Who owns/publishes JevBench is unresolved from primary sources. No TypeSafe page reviewed mentions JevBench. Third-party descriptions conflict: DataCamp calls it "TypeSafe's decision benchmark"; a search-result summary of parallel.ai attributes "JevBench" to "Benchmark Heaven" with composite Intelligence/Calibration scores (Jev 1.13.0: 63.6 / 90.6; Jev 1.14.0: 59.9 / 90.1). Neither was verified. — [DataCamp (third-party)](https://www.datacamp.com/blog/gemini-decision-1); [parallel.ai (third-party, search snippet only)](https://parallel.ai/articles/jevbench-benchmark)
- Google does not state prompt format, how benchmark items were mapped to noul/choice/score questions, number of runs, or how competitor APIs were called.

## 5. Does any vendor report perplexity, or log-loss normalized by ln(number of options)?

### Takeaway
No. No vendor source reviewed reports perplexity, log-loss, cross-entropy, negative log-likelihood, or any option-count-normalized log-loss (log-loss / ln K), nor Brier score.

### Cited Findings
- Google's only probabilistic-quality metric is "Top-1 ECE"; all other rows are Top-1 Accuracy or Macro-F1 and price. — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- OpenAI's launch post contains no ECE, Brier, log-loss, F1 or AUROC and no benchmark table. — [OpenAI](https://openai.com/index/decisions-api/)
- TypeSafe's AI primer names no evaluation metric at all (no accuracy, log-loss, Brier, ECE, perplexity, AUROC); the anti-benchmark post mentions none of calibration, log loss, Brier, ECE or perplexity. — [AI primer](https://docs.typesafe.ai/introduction/machine-learning-primer.md); [TypeSafe blog](https://typesafe.ai/blog/antibenchmaxxing)
- The only normalization by option count in vendor material is TypeSafe's confidence formula `(p_max − 1/n)/(1 − 1/n)`, a confidence statistic, not an evaluation metric. — [TypeSafe Confidence](https://docs.typesafe.ai/confidence.md)
- Third-party (not vendor): a search-result summary of one independent review states TypeSafe publishes no calibration error, reliability plot, Brier score or log loss for Jev on any dataset; consistent with the primary pages reviewed here. Source page not fetched. — [vals.ai (third-party, search snippet only)](https://vals.ai/blogs/independent-evaluation-of-jev)

### Inferences
- A perplexity / normalized-log-loss benchmark would be measuring something no vendor has published; there are no vendor numbers to reproduce or reconcile against for those metrics. The only reproducible vendor calibration targets are Google's four Top-1 ECE values.

### Gaps
- Third-party academic work may use log-loss-type metrics (e.g. arXiv 2610.11392 "TypedBench: A Benchmark for Calibration, Framing Sensitivity, and Cost in System One Decision Models"; arXiv 2610.00346; arXiv 2611.26509 "GLiDE"), seen only as search-result titles and outside this vendor-only scope; not fetched. — [arXiv 2610.11392](https://arxiv.org/pdf/2610.11392)

## 6. Does any vendor compare against other vendors' decision models or general LLMs, and with which metric?

### Takeaway
Google is the only vendor that publishes a head-to-head against the other two decision models (Top-1 Accuracy / Macro-F1 on 7 shared benchmarks, Top-1 ECE, total price) plus one general LLM. TypeSafe compares only against general LLMs on cost/latency (and an embedding baseline in one cookbook); OpenAI compares only against its own Responses API on speed.

### Cited Findings
- Google vs TypeSafe Jev 1.14, GPT-6 Luna (OpenAI Decisions API) and Gemini 3.5 Flash-Lite (Interactions API, minimal thinking): Gemini Decision 1 is top on 7 of 9 rows; Jev 1.14 is top on Mind2Web Multimodal (86.8% vs 86.2%) and When2Call (82.0% vs 79.9%) and has the lowest total price ($0.68 vs $0.88 Gemini, $0.93 Luna, $4.14 Flash-Lite); Top-1 ECE ordering Gemini 0.0250 < Jev 0.0494 < Luna 0.0721 < Flash-Lite 0.2104. — [Google blog benchmark image](https://storage.googleapis.com/gweb-uniblog-publish-prod/images/gemini-decision__benchmarks__tab.width-1200.format-webp_3LrengT.webp)
- Google's post text names only Gemini 3.5 Flash-Lite ("nearly 5x cheaper across the shared benchmark suite"); the competitor names appear only in the image. — [Google blog](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)
- TypeSafe vs general LLMs: cost and latency only (input $0.20–$10/MTok vs $0.042; 3–329 s vs 70–500 ms; 193.6x / 444.6x headline); reference answers built from GPT-6 Astra and Fable 5.1; a side-by-side demo notes the only disagreement with GPT-5.6 Terra was on "Churn likelihood level"; "238x Lower input price than Claude Fable 5.1". No accuracy or calibration metric in the text. — [TypeSafe launch post](https://typesafe.ai/blog/introducing-system-one-models-and-jev); [typesafe.ai](https://typesafe.ai)
- TypeSafe vs embedding baseline: film retrieval, right film first 78% (Jev three-step) vs 33% (`text-embedding-3-small` shortlist). — [Infinite cardinality choice cookbook](https://docs.typesafe.ai/cookbooks/infinite_cardinality_choice.md)
- TypeSafe publishes no comparison against OpenAI's or Google's decision models on any page reviewed (blog index lists none). — [TypeSafe blog index](https://typesafe.ai/blog)
- OpenAI compares only to the Responses API / GPT-6 Luna on speed ("up to 10x faster"); customer quotes compare to "available frontier models" (Datadog) with "comparable accuracy". No comparison with Jev or Gemini Decision 1. — [OpenAI](https://openai.com/index/decisions-api/)
- Third-party corroboration of Google's table: DataCamp reproduces the same numbers and describes them as Google's own evaluations. — [DataCamp (third-party)](https://www.datacamp.com/blog/gemini-decision-1)

### Inferences
- Google's comparison is a vendor self-evaluation with the vendor's own model winning on calibration and most accuracy rows; with no methodology beyond one footnote it is not independently reproducible as published. The footnote's rule (unacceptable requests scored incorrect, full-benchmark denominator) penalizes models with tighter input limits (e.g. option-count, context or modality limits), which may affect the Jev and Luna columns.
- Third-party ECE measurements seen in search snippets put Jev's ECE much higher (0.121–0.161 in two independent tests) than Google's 0.0494 for Jev; these use different datasets and were not verified, but indicate ECE values are highly dataset- and method-dependent. — [wotai.co (third-party, search snippet only)](https://wotai.co/blog/typesafe-jev-vs-claude-haiku-tested)

### Gaps
- No vendor response by TypeSafe or OpenAI to Google's table was found (not specifically searched beyond the blog index and launch pages).
- OpenAI community-forum accuracy comparisons between Luna and Jev are user posts, not OpenAI claims, and were seen only as search snippets. — [OpenAI Developer Community (user posts)](https://community.openai.com/t/results-from-toy-experiments-with-decisions-api/1404010)
