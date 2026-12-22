import { z } from "zod";

import {
  createEvaluatorSubmitClientAction,
  type ApprovalSource,
  type EvaluatorSubmitResult,
} from "@phoenix/agent/tools/approval";
import { parseEmptyToolInput } from "@phoenix/agent/tools/emptyToolInput";
import { normalizeAliases } from "@phoenix/agent/tools/playgroundPrompt";
import { isOperationCallApprovalGranted } from "@phoenix/agent/uiOperations/scriptApprovalGrant";
import { parseUIOperationCallContext } from "@phoenix/agent/uiOperations/types";
import type { AgentClientActionResult } from "@phoenix/store/agentStore";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";

export type BuiltInEvaluatorDraftSnapshot = {
  mode: "create" | "update";
  /** The built-in this evaluator runs, e.g. "contains". */
  builtInEvaluator: string;
  name: string;
  description: string;
  inputs: readonly string[];
  requiredInputs: readonly string[];
  inputMapping: EvaluatorInputMapping;
  /** Fixed by the built-in; shown so the agent knows what it records. */
  outputConfigs: readonly AnnotationConfig[];
};

/**
 * Reads the inputs from a built-in's input schema as-is: some built-ins, such
 * as json_distance, declare inputs without a `type`.
 */
export function getBuiltInEvaluatorInputs(inputSchema: unknown): {
  inputs: string[];
  requiredInputs: string[];
} {
  if (!isStringKeyedObject(inputSchema)) {
    return { inputs: [], requiredInputs: [] };
  }
  const { properties, required } = inputSchema;
  return {
    inputs: isStringKeyedObject(properties) ? Object.keys(properties) : [],
    requiredInputs: Array.isArray(required)
      ? required.filter((name): name is string => typeof name === "string")
      : [],
  };
}

const inputMappingSchema = z
  .preprocess(
    (input) =>
      normalizeAliases(input, {
        pathMapping: ["path_mapping"],
        literalMapping: ["literal_mapping"],
      }),
    z.object({
      pathMapping: z.record(z.string(), z.string()).optional(),
      literalMapping: z
        .record(z.string(), z.union([z.string(), z.number(), z.boolean()]))
        .optional(),
    })
  )
  .transform(
    (value): EvaluatorInputMapping => ({
      pathMapping: value.pathMapping ?? {},
      literalMapping: value.literalMapping ?? {},
    })
  );

const editOperationSchema = z.preprocess(
  (input) => normalizeAliases(input, { inputMapping: ["input_mapping"] }),
  z.discriminatedUnion("type", [
    z.object({ type: z.literal("set_name"), name: z.string() }),
    z.object({ type: z.literal("set_description"), description: z.string() }),
    z.object({
      type: z.literal("set_input_mapping"),
      inputMapping: inputMappingSchema,
    }),
  ])
);

export const editBuiltInEvaluatorDraftInputSchema = z.object({
  operations: z.array(editOperationSchema).min(1),
});

export type EditBuiltInEvaluatorDraftOperation = z.infer<
  typeof editOperationSchema
>;

export type BuiltInEvaluatorDraftHost = {
  getSnapshot: () => BuiltInEvaluatorDraftSnapshot;
  applyOperations: (
    operations: EditBuiltInEvaluatorDraftOperation[]
  ) =>
    | { ok: true; output: BuiltInEvaluatorDraftSnapshot }
    | { ok: false; error: string };
  submit: (options: {
    approvalSource: ApprovalSource;
  }) => Promise<EvaluatorSubmitResult>;
};

const NOT_MOUNTED_ERROR =
  "No built-in evaluator form is open; cannot reach the draft.";

/**
 * Applies operations to a snapshot, refusing the whole edit when one would
 * map an input the built-in does not take.
 */
export function applyBuiltInEvaluatorDraftOperations({
  snapshot,
  operations,
}: {
  snapshot: BuiltInEvaluatorDraftSnapshot;
  operations: EditBuiltInEvaluatorDraftOperation[];
}):
  | { ok: true; draft: BuiltInEvaluatorDraftSnapshot }
  | { ok: false; error: string } {
  let draft = snapshot;
  for (const operation of operations) {
    switch (operation.type) {
      case "set_name":
        draft = { ...draft, name: operation.name };
        break;
      case "set_description":
        draft = { ...draft, description: operation.description };
        break;
      case "set_input_mapping": {
        const { pathMapping, literalMapping } = operation.inputMapping;
        const unknownInputs = [
          ...Object.keys(pathMapping),
          ...Object.keys(literalMapping),
        ].filter((input) => !draft.inputs.includes(input));
        if (unknownInputs.length > 0) {
          return {
            ok: false,
            error:
              `Nothing was changed: ${draft.builtInEvaluator} takes only ` +
              `${draft.inputs.join(", ")}, not ${unknownInputs.join(", ")}.`,
          };
        }
        draft = { ...draft, inputMapping: operation.inputMapping };
        break;
      }
    }
  }
  return { ok: true, draft };
}

export function createReadBuiltInEvaluatorDraftClientAction({
  getDraftHost,
}: {
  getDraftHost: () => BuiltInEvaluatorDraftHost | null;
}) {
  return async (): Promise<AgentClientActionResult> => {
    const host = getDraftHost();
    return host
      ? { ok: true, output: host.getSnapshot() }
      : { ok: false, error: NOT_MOUNTED_ERROR };
  };
}

/** Applies edits under the enclosing script's approval, as decision edits do. */
export function createEditBuiltInEvaluatorDraftClientAction({
  getDraftHost,
  shouldAutoAccept = () => false,
}: {
  getDraftHost: () => BuiltInEvaluatorDraftHost | null;
  shouldAutoAccept?: () => boolean;
}) {
  return async (
    input: unknown,
    context?: unknown
  ): Promise<AgentClientActionResult> => {
    const callContext = parseUIOperationCallContext(context);
    if (!callContext) {
      return {
        ok: false,
        error:
          "Cannot edit the built-in evaluator draft without an operation call context.",
      };
    }
    const parsed = editBuiltInEvaluatorDraftInputSchema.safeParse(input);
    if (!parsed.success) {
      return {
        ok: false,
        error: `Invalid evaluators.builtin.edit input: ${parsed.error.issues
          .map(({ path, message }) =>
            path.length ? `${path.join(".")}: ${message}` : message
          )
          .join("; ")}`,
      };
    }
    if (
      !shouldAutoAccept() &&
      !isOperationCallApprovalGranted(callContext.callId)
    ) {
      return {
        ok: false,
        error:
          "Editing the built-in evaluator draft needs an approved script; describe the change in write_description.",
      };
    }
    const host = getDraftHost();
    if (!host) {
      return { ok: false, error: NOT_MOUNTED_ERROR };
    }
    return host.applyOperations(parsed.data.operations);
  };
}

export function createTestBuiltInEvaluatorDraftClientAction({
  runEvaluatorPreview,
}: {
  runEvaluatorPreview: () => Promise<AgentClientActionResult>;
}) {
  return async (input: unknown): Promise<AgentClientActionResult> => {
    if (!parseEmptyToolInput(input)) {
      return {
        ok: false,
        error: "Invalid evaluators.builtin.test input. Expected {}.",
      };
    }
    return runEvaluatorPreview();
  };
}

export function createSubmitBuiltInEvaluatorDraftClientAction({
  getDraftHost,
  shouldAutoAccept = () => false,
}: {
  getDraftHost: () => BuiltInEvaluatorDraftHost | null;
  shouldAutoAccept?: () => boolean;
}) {
  return createEvaluatorSubmitClientAction({
    getDraftHost,
    parseInput: parseEmptyToolInput,
    invalidInputError: "Invalid evaluators.builtin.submit input. Expected {}.",
    notMountedError: NOT_MOUNTED_ERROR,
    shouldAutoAccept,
  });
}
