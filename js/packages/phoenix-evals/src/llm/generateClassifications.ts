import { generateObject, NoObjectGeneratedError } from "ai";
import { z } from "zod";

import { decideClassifications } from "../decision/decideClassifications";
import { getTelemetryOptions } from "../telemetry";
import type {
  ClassificationCriterion,
  ClassificationOutcome,
  WithLLM,
} from "../types/evals";
import type { WithTelemetry } from "../types/otel";
import type { WithPrompt } from "../types/prompts";
import { isDecisionModel } from "../utils/isDecisionModel";
import { buildLabelSchema } from "./buildLabelSchema";

export type ClassifyCriteriaArgs = WithLLM &
  WithTelemetry &
  WithPrompt & {
    /**
     * The criteria to classify the prompt against. Names must be unique; one
     * outcome is returned per criterion, in the order given.
     */
    criteria: readonly [ClassificationCriterion, ...ClassificationCriterion[]];
  };

type CriterionAnswerSchema = z.ZodObject<{
  explanation: z.ZodString;
  label: z.ZodType<string>;
}>;

/**
 * Answer several classification questions about one prompt in a single
 * request, returning one outcome per criterion in the order given.
 *
 * With a language model, every criterion is a required property of one
 * `generateObject` schema, keyed by its name, whose label is constrained to
 * the criterion's labels; each answer carries an explanation. With an AI SDK
 * decision model, every criterion is a choice question in one
 * `experimental_decide` call, and answers carry label probabilities instead of
 * an explanation.
 *
 * A criterion that can't be classified becomes a `failed` outcome without
 * discarding the other criteria: a provider that doesn't enforce the schema
 * may answer one criterion with an unknown label or omit it, and a decision
 * model may refuse one question.
 *
 * @example
 * ```ts
 * const outcomes = await generateClassifications({
 *   model: openai("gpt-6-luna"),
 *   prompt: "Review: the product broke after a day.",
 *   criteria: [
 *     {
 *       name: "sentiment",
 *       instruction: "What is the sentiment of the review?",
 *       labels: { positive: null, negative: null },
 *     },
 *   ],
 * });
 * ```
 */
export async function generateClassifications(
  args: ClassifyCriteriaArgs
): Promise<ClassificationOutcome[]> {
  const { criteria, model, telemetry, ...prompt } = args;

  if (isDecisionModel(model)) {
    return decideClassifications({ model, criteria, prompt, telemetry });
  }

  const answerSchemas = criteria.map(
    (criterion): [ClassificationCriterion, CriterionAnswerSchema] => [
      criterion,
      z.object({
        explanation: z.string(),
        label: buildLabelSchema(criterion.labels),
      }),
    ]
  );
  const schema = z.object(
    Object.fromEntries(
      answerSchemas.map(([criterion, answerSchema]) => [
        criterion.name,
        answerSchema.describe(criterion.instruction),
      ])
    )
  );

  try {
    const result = await generateObject({
      model,
      schema,
      telemetry: getTelemetryOptions({
        functionId: "generateClassifications",
        telemetry,
      }),
      // AI SDK 7 rejects system messages inside `messages` by default; keep
      // accepting them since prompt templates may include system messages.
      allowSystemInMessages: true,
      ...prompt,
    });
    return criteria.map((criterion): ClassificationOutcome => {
      const answer = result.object[criterion.name];
      if (answer === undefined) {
        throw new Error(
          `The model returned no answer for criterion '${criterion.name}'.`
        );
      }
      return {
        name: criterion.name,
        status: "classified",
        result: { label: answer.label, explanation: answer.explanation },
      };
    });
  } catch (error) {
    const generatedObject = NoObjectGeneratedError.isInstance(error)
      ? parseJsonObject(error.text)
      : undefined;
    if (generatedObject === undefined) {
      throw error;
    }
    return answerSchemas.map(([criterion, answerSchema]) =>
      parseCriterionAnswer({
        criterion,
        answerSchema,
        answer: generatedObject[criterion.name],
      })
    );
  }
}

/**
 * Parse text the model generated into a JSON object, or `undefined` when the
 * text is missing or isn't a JSON object.
 */
function parseJsonObject(
  text: string | undefined
): Partial<Record<string, unknown>> | undefined {
  if (text === undefined) {
    return undefined;
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch (error) {
    if (error instanceof SyntaxError) {
      return undefined;
    }
    throw error;
  }
  const isJsonObject =
    typeof parsed === "object" && parsed !== null && !Array.isArray(parsed);
  return isJsonObject
    ? (parsed as Partial<Record<string, unknown>>)
    : undefined;
}

/**
 * Validate one criterion's part of an object that failed the full schema, so
 * the criteria the model answered correctly keep their results.
 *
 * @param params.criterion - the criterion the answer belongs to
 * @param params.answerSchema - the schema of one valid answer for the criterion
 * @param params.answer - the value the model generated for the criterion
 */
function parseCriterionAnswer({
  criterion,
  answerSchema,
  answer,
}: {
  criterion: ClassificationCriterion;
  answerSchema: CriterionAnswerSchema;
  answer: unknown;
}): ClassificationOutcome {
  const parsedAnswer = answerSchema.safeParse(answer);
  if (parsedAnswer.success) {
    return {
      name: criterion.name,
      status: "classified",
      result: {
        label: parsedAnswer.data.label,
        explanation: parsedAnswer.data.explanation,
      },
    };
  }
  const label = getLabel(answer);
  if (label !== undefined && !(label in criterion.labels)) {
    return {
      name: criterion.name,
      status: "failed",
      failure: {
        kind: "invalid_label",
        reason: `The model answered criterion '${criterion.name}' with '${label}', which is not one of its labels: ${Object.keys(criterion.labels).join(", ")}.`,
      },
    };
  }
  return {
    name: criterion.name,
    status: "failed",
    failure: {
      kind: "error",
      reason:
        answer === undefined || answer === null
          ? `The model returned no answer for criterion '${criterion.name}'.`
          : `The model's answer for criterion '${criterion.name}' does not match the expected shape.`,
    },
  };
}

function getLabel(answer: unknown): string | undefined {
  if (typeof answer !== "object" || answer === null || !("label" in answer)) {
    return undefined;
  }
  return typeof answer.label === "string" ? answer.label : undefined;
}
