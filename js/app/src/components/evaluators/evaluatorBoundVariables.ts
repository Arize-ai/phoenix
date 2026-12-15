import type {
  EvaluatorInputMapping,
  EvaluatorRecordKind,
  ProjectEvaluatorRecordKind,
} from "@phoenix/types";

/**
 * A value a span, trace, or session carries under `metadata`, mapped with the
 * path `metadata.<name>`. Mirrors the server's
 * `phoenix.server.online_eval.bound_variables`;
 * `scripts/ci/check_evaluator_bound_variables.py` keeps the two in sync.
 */
export type EvaluatorBoundVariable = {
  name: string;
  type: "text" | "number" | "object" | "list";
  /** Omitted where the name already says it. */
  description?: string;
};

const SPAN_BOUND_VARIABLES: EvaluatorBoundVariable[] = [
  { name: "name", type: "text" },
  { name: "span_kind", type: "text", description: "LLM, TOOL, CHAIN, …" },
  { name: "status_code", type: "text", description: "OK, ERROR, or UNSET." },
  { name: "status_message", type: "text" },
  { name: "latency_ms", type: "number" },
  { name: "span_id", type: "text" },
  { name: "trace_id", type: "text" },
  { name: "parent_id", type: "text" },
];

const SESSION_BOUND_VARIABLES: EvaluatorBoundVariable[] = [
  {
    name: "user_id",
    type: "text",
    description: "From the session's first trace.",
  },
  { name: "first_input", type: "text" },
  { name: "last_output", type: "text" },
  { name: "duration_ms", type: "number" },
  { name: "num_traces", type: "number" },
  { name: "num_traces_with_error", type: "number" },
  { name: "llm_span_count", type: "number" },
  { name: "tool_span_count", type: "number" },
  { name: "token_count_prompt", type: "number" },
  { name: "token_count_completion", type: "number" },
  { name: "token_count_total", type: "number" },
  { name: "prompt_cost", type: "number" },
  { name: "completion_cost", type: "number" },
  { name: "total_cost", type: "number" },
  { name: "session_id", type: "text" },
];

const TRACE_BOUND_VARIABLES: EvaluatorBoundVariable[] = [
  { name: "latency_ms", type: "number" },
  { name: "num_spans", type: "number" },
  {
    name: "error_count",
    type: "number",
    description: "Spans with an ERROR status.",
  },
  { name: "llm_span_count", type: "number" },
  { name: "tool_span_count", type: "number" },
  { name: "token_count_prompt", type: "number" },
  { name: "token_count_completion", type: "number" },
  { name: "token_count_total", type: "number" },
  { name: "prompt_cost", type: "number" },
  { name: "completion_cost", type: "number" },
  { name: "total_cost", type: "number" },
  { name: "trace_id", type: "text" },
];

/** Mirrors the server's `<RECORD_KIND>_METADATA_FIELD_NAMES`. */
const SPAN_METADATA_FIELDS: EvaluatorBoundVariable[] = [
  { name: "start_time", type: "text" },
  { name: "end_time", type: "text" },
  { name: "attributes", type: "object" },
  { name: "events", type: "list" },
  { name: "annotations", type: "object", description: "Grouped by name." },
];

const SESSION_METADATA_FIELDS: EvaluatorBoundVariable[] = [
  { name: "start_time", type: "text" },
  { name: "end_time", type: "text" },
  { name: "turns", type: "list", description: "Oldest first." },
];

const TRACE_METADATA_FIELDS: EvaluatorBoundVariable[] = [
  { name: "start_time", type: "text" },
  { name: "end_time", type: "text" },
  { name: "attributes", type: "object", description: "From the root span." },
  { name: "events", type: "list", description: "From the root span." },
  {
    name: "trace_annotations",
    type: "object",
    description: "Grouped by name.",
  },
];

/** The keys of each `metadata.turns` entry. */
export const SESSION_TURN_FIELDS = [
  "input",
  "output",
  "metadata",
  "event_time",
  "span_id",
] as const;

/** The keys of each `metadata.annotations` entry. */
export const SPAN_ANNOTATION_FIELDS = [
  "label",
  "score",
  "explanation",
  "metadata",
  "annotator_kind",
  "user_id",
  "username",
  "email",
] as const;

const BOUND_VARIABLES_BY_RECORD_KIND: Record<
  ProjectEvaluatorRecordKind,
  EvaluatorBoundVariable[]
> = {
  span: SPAN_BOUND_VARIABLES,
  trace: TRACE_BOUND_VARIABLES,
  session: SESSION_BOUND_VARIABLES,
};

const METADATA_FIELDS_BY_RECORD_KIND: Record<
  ProjectEvaluatorRecordKind,
  EvaluatorBoundVariable[]
> = {
  span: SPAN_METADATA_FIELDS,
  trace: TRACE_METADATA_FIELDS,
  session: SESSION_METADATA_FIELDS,
};

const PROJECT_EVALUATOR_RECORD_KINDS = Object.keys(
  BOUND_VARIABLES_BY_RECORD_KIND
) as ProjectEvaluatorRecordKind[];

/**
 * Returns the record kind's metadata values, attributes first and ids last.
 * A dataset example has none.
 */
export function getEvaluatorBoundVariables(
  recordKind: EvaluatorRecordKind
): EvaluatorBoundVariable[] {
  return recordKind === "dataset"
    ? []
    : BOUND_VARIABLES_BY_RECORD_KIND[recordKind];
}

/** Returns the record kind's other `metadata` fields, such as timestamps. */
export function getEvaluatorMetadataFields(
  recordKind: EvaluatorRecordKind
): EvaluatorBoundVariable[] {
  return recordKind === "dataset"
    ? []
    : METADATA_FIELDS_BY_RECORD_KIND[recordKind];
}

export function getEvaluatorMetadataEntries(
  recordKind: EvaluatorRecordKind
): EvaluatorBoundVariable[] {
  const fields = getEvaluatorMetadataFields(recordKind);
  const isContainer = ({ type }: EvaluatorBoundVariable) =>
    type === "object" || type === "list";
  return [
    ...fields.filter(isContainer),
    ...getEvaluatorBoundVariables(recordKind),
    ...fields.filter((field) => !isContainer(field)),
  ];
}

export function getEvaluatorMetadataEntryNames(
  recordKind: EvaluatorRecordKind
): Set<string> {
  return new Set(
    getEvaluatorMetadataEntries(recordKind).map(({ name }) => name)
  );
}

/**
 * Drops paths into `metadata` names the record kind doesn't have. The server
 * fails an evaluation on a path that matches nothing.
 */
export function dropOtherRecordKindPathMappings({
  inputMapping,
  recordKind,
}: {
  inputMapping: EvaluatorInputMapping;
  recordKind: ProjectEvaluatorRecordKind;
}): EvaluatorInputMapping {
  const ownNames = getEvaluatorMetadataEntryNames(recordKind);
  const staleNames = PROJECT_EVALUATOR_RECORD_KINDS.filter(
    (otherRecordKind) => otherRecordKind !== recordKind
  )
    .flatMap((otherRecordKind) => [
      ...getEvaluatorMetadataEntryNames(otherRecordKind),
    ])
    .filter((name) => !ownNames.has(name));
  const pathMapping = Object.fromEntries(
    Object.entries(inputMapping.pathMapping).filter(
      ([, path]) =>
        !staleNames.some((name) =>
          isPathRootedAt({ path, root: `metadata.${name}` })
        )
    )
  );
  return { ...inputMapping, pathMapping };
}

/** `metadata.turns` and `metadata.turns[0]` are rooted there; `metadata.turnsX` is not. */
function isPathRootedAt({
  path,
  root,
}: {
  path: string;
  root: string;
}): boolean {
  if (!path.startsWith(root)) {
    return false;
  }
  const next = path.charAt(root.length);
  return next === "" || next === "." || next === "[";
}
