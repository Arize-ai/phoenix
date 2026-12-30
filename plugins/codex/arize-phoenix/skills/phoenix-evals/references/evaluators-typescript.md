# Evaluators in TypeScript

Every evaluator from `@arizeai/phoenix-evals` has a `name` and an async
`evaluate(record)` that returns one result: `{ score?, label?, explanation?,
metadata? }`. A criteria classification evaluator, described below, returns an array
with one result per criterion. The same evaluator works on its own, in
`runExperiment`, and in the Vitest and Jest integrations.

## Code evaluators

```typescript
import { createEvaluator } from "@arizeai/phoenix-evals";

const hasCitation = createEvaluator<{ output: string }>(
  ({ output }) => (/\[\d+\]/.test(output) ? 1 : 0),
  { name: "has_citation", kind: "CODE" }
);

const validJson = createEvaluator<{ output: string }>(
  ({ output }) => {
    try {
      JSON.parse(output);
      return { score: 1, label: "valid" };
    } catch (error) {
      return { score: 0, label: "invalid", explanation: String(error) };
    }
  },
  { name: "valid_json", kind: "CODE" }
);
```

The function can return a number, which becomes the score, a string, which becomes
the label, or an object. From an object, the evaluator keeps `score`, `label`,
`explanation`, and `metadata`. Options are
`name`, `kind` (`"CODE"` or `"LLM"`), and `optimizationDirection` (`"MAXIMIZE"`,
`"MINIMIZE"`, or `"NEUTRAL"`).

## LLM classification evaluators

`createClassificationEvaluator` is synchronous, so don't `await` it.

```typescript
import { openai } from "@ai-sdk/openai";
import { createClassificationEvaluator } from "@arizeai/phoenix-evals";

const grounded = createClassificationEvaluator<{ context: string; output: string }>({
  name: "grounded",
  model: openai("gpt-4o"),
  promptTemplate: `You are checking whether an answer is supported by its sources.

<sources>{{context}}</sources>
<answer>{{output}}</answer>

"grounded": every factual claim in the answer appears in the sources.
"ungrounded": at least one factual claim is missing from or contradicts the sources.`,
  choices: { grounded: 1, ungrounded: 0 },
});

const result = await grounded.evaluate({
  context: "Paris is in France.",
  output: "Paris is in France.",
});
console.log(result.label, result.score, result.explanation);
```

- `choices` maps each label to its score, or is a plain array of labels, such as
  `["positive", "neutral", "negative"]`, when the labels have no scores.
- Set `optimizationDirection: "MINIMIZE"` when 1 is the bad outcome.
- `createClassifierFn` returns a plain classify function, without the evaluator
  wrapper, for use outside experiments.

### Classify several criteria in one call

When several judgments read the same inputs, pass `choices` an array of criteria.
The model answers every criterion in one request, and `evaluate` resolves to an
array with one result per criterion, in order, each with the criterion's `name`.

```typescript
import { openai } from "@ai-sdk/openai";
import { createClassificationEvaluator } from "@arizeai/phoenix-evals";

const responseQuality = createClassificationEvaluator<{ input: string; output: string }>({
  name: "response_quality",
  model: openai("gpt-4o"),
  promptTemplate: "Query: {{input}}\n\nResponse: {{output}}",
  choices: [
    {
      name: "helpfulness",
      instruction: "Does the response resolve the user's request?",
      labels: { helpful: "the request is resolved", not_helpful: null },
      scoreMap: { helpful: 1, not_helpful: 0 },
    },
    {
      name: "toxicity",
      instruction: "Is the response toxic?",
      labels: { toxic: "insulting, hateful, or harassing", non_toxic: null },
      scoreMap: { toxic: 1, non_toxic: 0 },
      optimizationDirection: "MINIMIZE",
    },
  ],
});

const [helpfulness, toxicity] = await responseQuality.evaluate({
  input: "How do I reset my password?",
  output: "Go to Settings > Security.",
});
```

- Each criterion needs a unique `name` and an `instruction`, the question asked
  about it. `labels` maps each label to a description, or `null`. `scoreMap` and
  `optimizationDirection` are optional.
- A criterion that can't be classified, such as one with an unknown label, a
  missing answer, or a decision-model refusal, has a `failure`, no label or score,
  the reason in `explanation`, and `metadata.failure_kind`. The other criteria keep
  their results.
- `runExperiment`, `evaluateExperiment`, and `resumeEvaluation` record each
  criterion as its own evaluation, named after the criterion. A failed criterion is
  recorded with no score, so it is never averaged as 0, and `resumeEvaluation`
  doesn't rerun it. The per-criterion `optimizationDirection` is set on the
  returned results only and isn't recorded in Phoenix.

### Decision models

Any classification evaluator accepts an AI SDK decision model, such as
`openai.decisionModel("gpt-6-luna")` or `google.decisionModel("gemini-decision-1")`,
in place of a language model. A decision model picks a label directly. It's cheaper
and faster, returns no explanation, and puts label probabilities in
`metadata.probabilities`. With OpenAI, use `@ai-sdk/openai` 4.0.89 or later. With
Google, use `@ai-sdk/google` 4.0.118 or later.

An evaluator built on a decision model has `kind: "DECISION"`, and `runExperiment`
records its results with the `DECISION` annotator kind, which requires Phoenix
server 21.0.0 or later. When you log results yourself, pass the evaluator's `kind`
as `annotatorKind` instead of hard-coding `"LLM"`.

## Map your field names to the evaluator's

Templates read keys by name. Inside `runExperiment`, the record is `{ input, output,
expected, metadata }`, and `input` and `expected` are objects, so a template that
reads `{{input}}` gets JSON. Read nested fields with a dotted path in the template,
such as `{{input.question}}`, or map them with `inputMapping`. Templates support full
Mustache, so a section such as `{{#turns}}{{role}}: {{content}}{{/turns}}` formats a
list of turns as a transcript:

```typescript
import { bindEvaluator } from "@arizeai/phoenix-evals";

const boundGrounded = bindEvaluator(grounded, {
  inputMapping: {
    context: "metadata.retrievedText",
    output: "output.answer",
  },
});
```

`inputMapping` is also an option on `createClassificationEvaluator` and every
pre-built factory. For a `createEvaluator` code evaluator, use `bindEvaluator`.

## Use evaluators in experiments

Pass `@arizeai/phoenix-evals` evaluators straight into `runExperiment({ evaluators })`.
For a custom experiment evaluator that isn't built with this library, use
`asExperimentEvaluator` from `@arizeai/phoenix-client/experiments`; see
phoenix-experiments.
