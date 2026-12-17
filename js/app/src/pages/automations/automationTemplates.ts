/**
 * Starter automations offered when creating one. A template fills the form;
 * nothing about a template is stored, so an automation made from one is an
 * ordinary automation the user can edit freely.
 */
export type AutomationTemplate = {
  id: string;
  name: string;
  /** One line on what the automation is for, shown on the template card. */
  description: string;
  icon: "AlertTriangle" | "DollarSign" | "Smile" | "Scale" | "PriceTags";
  /** Human-readable cadence shown on the card, matching `cronExpression`. */
  cadence: string;
  cronExpression: string;
  /** Whether the agent may only read. False lets it write annotations. */
  isReadOnly: boolean;
  instructions: string;
};

export const AUTOMATION_TEMPLATES: AutomationTemplate[] = [
  {
    id: "error-triage",
    name: "Daily error triage",
    description:
      "Group new errors by root cause and point at the traces worth opening first.",
    icon: "AlertTriangle",
    cadence: "Weekdays at 9:00",
    cronExpression: "0 9 * * 1-5",
    isReadOnly: true,
    instructions: `Triage errors in {{project_name}} since {{last_run_at}} (if never, use the last 24 hours).

1. Find the traces and spans that ended in an error status.
2. Group them by likely root cause: the failing span, the exception message and the model or tool involved.
3. For each group give the count, when it first appeared in this window, one representative trace ID, and whether it is new compared with the previous run.
4. Call out any group that is growing, and anything that looks like a regression after a deploy or prompt change.

Report the groups ordered by impact, then one recommended next step for the largest group.`,
  },
  {
    id: "cost-latency-audit",
    name: "Weekly cost and latency audit",
    description:
      "Find where tokens, dollars and seconds went, and what changed since last week.",
    icon: "DollarSign",
    cadence: "Mondays at 9:00",
    cronExpression: "0 9 * * 1",
    isReadOnly: true,
    instructions: `Audit cost and latency for {{project_name}} over the 7 days ending {{now}}.

1. Report total cost, total tokens, trace count, and p50 and p95 latency.
2. Break cost down by model, and list the five most expensive traces with their IDs.
3. Compare with the 7 days before and name what moved by more than 20 percent.
4. Suggest up to three concrete savings, such as a cheaper model for a specific span, prompt caching, or trimming a prompt that grew.

Keep every number traceable to a query you ran.`,
  },
  {
    id: "sentiment-digest",
    name: "User sentiment digest",
    description:
      "Read what users asked for, how they felt, and which topics are trending.",
    icon: "Smile",
    cadence: "Every day at 8:00",
    cronExpression: "0 8 * * *",
    isReadOnly: true,
    instructions: `Summarize what users of {{project_name}} talked about since {{last_run_at}} (if never, use the last 24 hours).

1. Sample up to 50 recent traces and read the user inputs and the final outputs.
2. Cluster the conversations into topics and estimate each topic's share.
3. Judge user sentiment per topic as positive, neutral or frustrated, quoting one short example each.
4. Flag any conversation where the user was clearly not helped, with its trace ID.

Finish with the one topic the team should look at first and why.`,
  },
  {
    id: "eval-health",
    name: "Eval health check",
    description:
      "Watch evaluator scores for drift and flag evaluators that stopped agreeing with people.",
    icon: "Scale",
    cadence: "Weekdays at 10:00",
    cronExpression: "0 10 * * 1-5",
    isReadOnly: true,
    instructions: `Check the health of evaluations in {{project_name}} since {{last_run_at}} (if never, use the last 24 hours).

1. List the annotation names produced by evaluators and their score or label distribution in this window.
2. Compare each with the window before and flag shifts that are larger than normal variation.
3. Where human annotations exist for the same spans, report how often the evaluator agrees with them.
4. Name evaluators that produced no results in this window; they may be failing or disabled.

Report one line per evaluator, then the single evaluator that most needs attention.`,
  },
  {
    id: "auto-annotate",
    name: "Auto-annotate traces",
    description:
      "Open-code recent traces with a short failure-mode label so patterns become filterable.",
    icon: "PriceTags",
    cadence: "Every hour",
    cronExpression: "0 * * * *",
    isReadOnly: false,
    instructions: `Open-code traces in {{project_name}} that arrived since {{last_run_at}} (if never, use the last hour).

1. Take up to 20 root spans from this window that do not yet have an annotation named "open_code".
2. Read each one and decide the best short label for what happened, such as "answered", "refused", "hallucinated", "tool_error" or "off_topic". Reuse labels from earlier runs before inventing a new one.
3. Write a span annotation named "open_code" with that label and a one-sentence explanation.

Report how many spans you annotated, the label counts, and any new label you introduced.`,
  },
];
