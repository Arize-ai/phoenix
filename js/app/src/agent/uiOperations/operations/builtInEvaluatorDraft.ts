import { z } from "zod";

import { editBuiltInEvaluatorDraftInputSchema } from "@phoenix/agent/tools/builtInEvaluatorDraft";

import type { UIOperationDescriptor } from "../types";
import { defineUIOperation } from "../types";

const ROUTE_HINT =
  "an open dataset built-in evaluator form (evaluators.openForEdit for a " +
  "saved one)";

const emptyInputSchema = z.strictObject({});

export const readBuiltInEvaluatorDraftOperation = defineUIOperation({
  name: "evaluators.builtin.read",
  description:
    "Read the open dataset built-in evaluator draft: the `builtInEvaluator` " +
    "it runs (e.g. contains, regex), its `name` and `description`, the " +
    "`inputs` it takes (including options such as case_sensitive) and which " +
    "are `requiredInputs`, the `inputMapping` from each input to a path on " +
    "the example or a fixed value, and the " +
    "`outputConfigs` it records, which the built-in fixes.",
  inputSchema: emptyInputSchema,
  operationKind: "read",
  defaultSuccessOutput: "Built-in evaluator draft read.",
  availability: { routeHint: ROUTE_HINT },
});

export const editBuiltInEvaluatorDraftOperation = defineUIOperation({
  name: "evaluators.builtin.edit",
  description:
    "Edit the open dataset built-in evaluator draft. Read it first with " +
    "evaluators.builtin.read. Operations: " +
    '{"type":"set_name","name":"has_greeting"}; ' +
    '{"type":"set_description","description":"..."}; ' +
    '{"type":"set_input_mapping","inputMapping":{"pathMapping":{"text":"output"},' +
    '"literalMapping":{"words":"hello,hi"}}}, which replaces the whole ' +
    "mapping, so keep the options you want to keep. Only the built-in's own " +
    "inputs can be mapped.",
  inputSchema: editBuiltInEvaluatorDraftInputSchema,
  operationKind: "approval",
  requireSession: true,
  defaultSuccessOutput: "Built-in evaluator draft edits applied.",
  availability: { routeHint: ROUTE_HINT },
});

export const testBuiltInEvaluatorDraftOperation = defineUIOperation({
  name: "evaluators.builtin.test",
  description:
    "Run the open dataset built-in evaluator draft on the focused example " +
    "through the form preview path. This previews the draft only and does " +
    "not persist, create, or update an evaluator.",
  inputSchema: emptyInputSchema,
  operationKind: "write",
  defaultSuccessOutput: "Built-in evaluator draft test run completed.",
  availability: { routeHint: ROUTE_HINT },
});

export const submitBuiltInEvaluatorDraftOperation = defineUIOperation({
  name: "evaluators.builtin.submit",
  description:
    "Save the open dataset built-in evaluator draft through the form's own " +
    "Add/Update path. Terminal save only; it does not modify the draft.",
  inputSchema: emptyInputSchema,
  operationKind: "write",
  defaultSuccessOutput: "Built-in evaluator saved.",
  availability: { routeHint: ROUTE_HINT },
});

export const builtInEvaluatorDraftOperations: UIOperationDescriptor[] = [
  readBuiltInEvaluatorDraftOperation,
  editBuiltInEvaluatorDraftOperation,
  testBuiltInEvaluatorDraftOperation,
  submitBuiltInEvaluatorDraftOperation,
];
