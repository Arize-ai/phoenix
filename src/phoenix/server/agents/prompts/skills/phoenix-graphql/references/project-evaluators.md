# Project (online) evaluators

A `ProjectEvaluator` binds an `Evaluator` (LLM, code, or decision) to a project with a scope: `evaluationTarget` (`SPAN`, `TRACE`, `SESSION`), `filterCondition`, `samplingRate`, `evaluationDelaySeconds`, `inputMapping { pathMapping literalMapping }`, `enabled`, `tracingEnabled`. Its `id` is the ProjectEvaluator node id that the evaluator pages' routes use, not `evaluator.id`. Each one writes annotations on the evaluated project named after the project evaluator (`<name>.<output>` when it has several outputs) and traces its own runs into a dedicated `traceProject`.

Below, each page under `/projects/<projectId>/evaluators` with the fields that back what it shows. Query the same fields so your numbers match the screen. Pages with a time range picker read it from the URL (`timeRangeKey`, e.g. `7d`, or `start`/`end`). If you cannot see it, say which range you used; the default is the last 7 days.

## Evaluators tab: `/projects/<projectId>/evaluators`

**Queue strip** (Status, In queue, Added/Completed/Net per hour, Oldest wait, Evaluation cost): `Project.evaluationQueue { queuedCount runningCount oldestWaitingAt addedPerMinute completedPerMinute removedPerMinute targets { evaluationTarget queuedCount } }`. The UI shows the per-minute rates times 60; Net per hour is added minus completed minus removed (cleared, or their trace or session was gone). Cost is `Project.evaluationActivity(timeRange) { cost excludesUntracedEvaluators }`. The server-wide queue is the top-level `evaluationQueue { status queuedCount ... projects(first: 5) { project { name } queuedCount } }`. The strip's menu has **Clear queue…**: `clearProjectQueuedEvaluations(input: { projectId })` returns `clearedCount`.

**Charts** (Added vs completed, Queue size, Evaluations, Lag p95, Failures and Cost over time by evaluator, and Resource share): `Project.evaluationActivity(timeRange, timeBinConfig: { scale: HOUR }) { groups { projectEvaluator { id name } evaluatedCount failedCount cost evaluationSeconds } series { timestamp queueSize groups { projectEvaluator { id } evaluatedCount failedCount addedCount lagP95Seconds cost } } }`. Resource share is a bar per evaluator with its total over the range and its share of the project's total. The largest by the selected measure each get a bar, and the rest share one Other bar. Its menu picks the measure, and the title follows it: Cost (`cost`), Evaluation time (`evaluationSeconds`) or Evaluation count (`evaluatedCount + failedCount`). Cost and time come from evaluator traces, so evaluators with tracing off add none.

**Table**, one row per `Project.evaluators(first, after, filter: { col: name, value })` edge (`evaluatorsFilter` in the URL is the search box):

| Column | Field |
| --- | --- |
| enabled switch | `enabled` |
| status | `runSummary.status`: `HEALTHY`, `DEGRADED` (oldest waiting evaluation over 10 minutes), `ERROR` (newest completed run was given up on, or a CODE evaluator's sandbox is turned off or removed), `STARTING`, `NEVER_RUN` (`allArrivalsDeclined` when everything that arrived was outside the filter or not sampled), `DISABLED` |
| in queue | `runSummary.queuedCount` (queued + running, retries included); `runningCount`, `oldestWaitingOrRetryingAt` |
| results (mean score / labels; can be hidden under Columns) | `annotationScoreMetrics(timeRange, previousTimeRange, timeBinConfig) { annotationName summary { meanScore count labelFractions { label fraction } } previousSummary { meanScore } }`, over the page range capped at 30 days |
| failure rate | `failureSummary(timeRange) { failureRate failedCount evaluatedCount lastFailedAt lastError }` |
| lag p95 | `lag(timeRange) { p95Seconds }` (also `p50Seconds`, `p99Seconds`) |
| eval time share | the evaluator's `evaluationSeconds` over the sum of all groups' in `Project.evaluationActivity(timeRange) { groups { projectEvaluator { id } evaluationSeconds } excludesUntracedEvaluators }`, so a share of this project's evaluation time over the range, traced runs only |
| total cost, avg cost / evaluation | `costSummary(timeRange) { total { cost } }` and that divided by `tracedEvaluationCount(timeRange)`; null for evaluators without model calls or with tracing off |
| kind, model, language, sandbox, target, filter, sampling | `evaluator { kind ... on LLMEvaluator { promptVersion { modelName modelProvider } } ... on DecisionEvaluator { decisionVersion { modelName modelProvider } } ... on CodeEvaluator { language sandboxConfig { name } } }`, `evaluationTarget`, `filterCondition`, `samplingRate` |

```graphql
query EvaluatorRows($projectId: ID!, $timeRange: TimeRange!, $previous: TimeRange!) {
  node(id: $projectId) {
    ... on Project {
      evaluators(first: 50) {
        edges { node {
          id name enabled evaluationTarget
          evaluator { kind }
          runSummary { status queuedCount runningCount oldestWaitingOrRetryingAt lastError }
          annotationScoreMetrics(timeRange: $timeRange, previousTimeRange: $previous) {
            annotationName
            summary { meanScore count labelFractions { label fraction } }
          }
        } }
      }
    }
  }
}
```

Row actions:

- **Enable switch**: `setProjectEvaluatorEnabled(input: { projectEvaluatorId, enabled })`. Turning one off clears its queued, not running, evaluations; when any are queued, the UI asks the human to confirm first. Re-enabling evaluates only what arrives afterwards. `setProjectEvaluatorsEnabled(input: { evaluators: [{ projectEvaluatorId, enabled }] })` does the same for several evaluators in one call.
- **Delete** (row menu): `deleteProjectEvaluators(input: { projectEvaluatorIds, deleteAssociatedPrompt })` returns `projectEvaluatorIds`. The dialog's checkbox, on by default, also deletes an LLM evaluator's prompt when nothing else uses it. Pass `false` to keep the prompt.
- Selecting two rows offers **Compare** (below).

Writes (enable/disable, clear queue, delete): before running one, say what it will change, including how many queued evaluations it clears (`runSummary.queuedCount - runningCount`). Prefer pointing the human to the switch or menu on this page so they see the result. If you run the mutation yourself, the open table may only update on refresh.

## Evaluators page: `/evaluators/project-evaluators`

Every project evaluator on the server, across projects. The top-level `evaluationActivity(timeRange, groupBy: PROJECT)` groups by project (`groups { project { id name } ... }`); `groupBy: PROJECT_EVALUATOR` gives one group per project evaluator (`groups { projectEvaluator { id name } project { name } ... }`).

- **Resource share** chart: the same bars as on the project page, over the whole server. Its menu also picks the Y axis: a bar per project (`PROJECT`) or per evaluator (`PROJECT_EVALUATOR`). The five largest by the selected measure each get a bar, and the rest share one Other bar.
- **server time share** column: the evaluator's `evaluationSeconds` over the sum of all groups' in `evaluationActivity(timeRange, groupBy: PROJECT_EVALUATOR)`, so a share of the server's evaluation time over the range. It differs from the project page's eval time share, which is of the project's time.

## Gallery and creation forms

The gallery (`/evaluators/gallery`) and the create, edit, and attach forms (`/evaluators/new/...`, `/evaluators/<id>/edit`) have UI operations (`evaluators.project.gallery.*`, `evaluators.project.scope.*`, `evaluators.project.bench.*`, the `evaluators.llm|code|decision.*` drafts, `evaluators.project.attach.*`). Use those, not mutations. The record table and inspector in a form are its test bench (`evaluators.project.bench.read/run`).

## Details page: `/projects/<projectId>/evaluators/<projectEvaluatorId>[/evaluations|/metrics|/traces|/versions]`

`node(id: $projectEvaluatorId) { ... on ProjectEvaluator { ... } }`:

- **Overview**: the stats cards use `createdAt`, `runSummary { status lastRunAt queuedCount oldestWaitingOrRetryingAt lastError }`, the eval time share (as in the table, over the page's time range), and `failureSummary(timeRange) { evaluatedCount failedCount }`. The scope card uses `evaluationTarget filterCondition samplingRate evaluationDelaySeconds`; Advanced uses `tracingEnabled`. The definition shows the LLM prompt (`evaluator { ... on LLMEvaluator { prompt { name } promptVersion { modelName modelProvider } promptVersionTag { name } } }`), the code source (`... on CodeEvaluator { language currentVersion { sourceCode } sandboxConfig { name } }`), or the decision (`... on DecisionEvaluator { decisionVersion { decision { name } modelName questions { ... } } scoringConfig { ... } }`), plus `inputMapping` and the output configs `evaluator { outputConfigs { ... on CategoricalAnnotationConfig { name values { label score } optimizationDirection } } }`.
- **Evaluations**: one row per span, trace, or session the evaluator judged, newest first by the trace's or session's start time: `evaluations(timeRange, first, after, filter: { annotationName, label }) { edges { node { startTime target { ... on Span { id name trace { traceId } } ... on Trace { traceId } ... on ProjectSession { id sessionId } } results { name label score explanation } evaluatorTrace { traceId } } } }`. `results` holds the latest annotation per annotation name, primary first. `evaluatorTrace` is null when tracing was off. `filter` keeps the targets whose latest annotation under that name has that label; the UI sets it from `evaluationOutput` (annotation name, primary by default) and `evaluationLabel` in the URL. The charts above the table: results over time (the Metrics tab's series, by trace or session start), Top labels (`distribution(timeRange, annotationName) { evaluatedCount labelCounts { label isOther count } }`, where `evaluatedCount` minus the label counts is results with no label), and, by the time each evaluation ran, evaluated and failed counts, cost, and latency (as on Metrics). Failed evaluations write no result, so they have no row. Opening a row shows the evaluated trace or session (`evaluations/<traceId>?selectedSpanNodeId=<Span.id>`, or `evaluations/<ProjectSession.id>`); the evaluator's own trace opens at `evaluations/evaluator-traces/<traceId>`.
- **Versions** (code evaluators only): the evaluator's version history and source diffs (`CodeEvaluator.versionCount`).
- **Traces**: the evaluator's own runs, `node(id: traceProject.id) { ... on Project { spans(timeRange, projectEvaluatorId) } }`. Empty when tracing is off.
- **Metrics**: score/label series of its annotations on the evaluated project (`spanAnnotationMetricsTimeSeries`, `traceAnnotationMetricsTimeSeries`, or `sessionAnnotationMetricsTimeSeries` with `annotationName` and `timeBinConfig`), plus the evaluator's evaluated and failed counts per bin (`evaluationCountTimeSeries(timeRange, timeBinConfig) { data { timestamp evaluatedCount failedCount } }`), and latency and cost read from `traceProject`.

## Compare page: `/projects/<projectId>/evaluators/compare?evaluatorId=<A>&evaluatorId=<B>`

The two must share a target. `Project.evaluatorComparison(evaluatorAId, evaluatorBId, timeRange)`:

- Stats: `coverage { evaluatedByBoth onlyA onlyB totalInRange }`, `populationSize`, `statistics { agreement cohensKappa spearmanRho disagreementCount }`.
- Matrix: `confusionMatrix` (rows follow `a.labels`, columns `b.labels`), with `a`/`b { annotationName labels threshold }`. Score outputs bin into flagged/unflagged at `threshold`.
- Distributions: shared records from `a`/`b { sharedDistribution { evaluatedCount meanScore labelCounts { label count } scoreBinEdges scoreBinCounts } }`. Each evaluator on its own uses `ProjectEvaluator.distribution(timeRange)`.
- Time series: the `*AnnotationMetricsTimeSeries` fields above, once per annotation name.
- Clicking a matrix cell (`compareSelection` in the URL) lists matching records with a filter on both annotations, e.g. `annotations['A'].label == "pass" and annotations['B'].label == "fail"` (`trace_annotations[...]` and `session_annotations[...]` for other targets). A row opens `compare/<traceId or session node id>`.
