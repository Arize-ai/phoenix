import type { DecisionAnnotation } from "@phoenix/components/annotation/decisionAnnotation";
import type { EvaluatorRecordKind } from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";
import { toContentPreview } from "@phoenix/utils/contentPreviewUtils";
import { safelyParseJSON } from "@phoenix/utils/jsonUtils";
import { keepLastCharacters } from "@phoenix/utils/textTransformUtils";

/** One evaluator's result on one record, as returned by the preview. */
export type RecordedRunResult = {
  readonly evaluatorName: string;
  readonly annotation: {
    readonly name: string;
    readonly label: string | null;
    readonly score: number | null;
    readonly explanation: string | null;
    readonly decision?: DecisionAnnotation | null;
  } | null;
  readonly error: string | null;
};

/**
 * A test run on one record. `fingerprint` captures the evaluator definition and
 * record data it ran with, so the result can be marked stale after either
 * changes.
 */
export type RecordedRun = { fingerprint: string } & (
  | {
      status: "running";
      /** The record's previous finished run, if any. */
      previous?: FinishedRecordedRun;
    }
  | { status: "done"; results: RecordedRunResult[] }
  | { status: "error"; message: string }
);

export type FinishedRecordedRun = Exclude<RecordedRun, { status: "running" }>;

/** A record the evaluator can be tested against. */
export type RecordedRunRow = {
  /** The record's node id, or {@link SAMPLE_ROW_KEY}. */
  key: string;
  /** The span's name, the trace's root span name, or the session's id. */
  name: string;
  /** The record's own identifier: span id, trace id, or session id. */
  recordId: string;
  /** A one-line preview of the record's input, or its output. */
  snippet?: string;
  spanKind?: string;
  startTime?: string;
  latencyMs?: number | null;
  /** A per-kind size summary, such as "12 spans · 3,400 tokens". */
  metric?: string;
  context: unknown;
  isSample: boolean;
  /** Set when the server can't build a context for this record. */
  unavailableReason?: string;
  /** An in-app path to the record's page. */
  href?: string;
};

export const SAMPLE_ROW_KEY = "__sample__";

/** Small enough that the first page fits the table without scrolling. */
export const DEFAULT_NUM_RECORDS_PER_PAGE = 10;

export type RecordedRunAnnotation = NonNullable<
  RecordedRunResult["annotation"]
>;

/** What a row shows as its result. See {@link getRecordedRunResultState}. */
export type RecordedRunResultState =
  | { kind: "unavailable" }
  | { kind: "running" }
  | { kind: "missing"; count: number }
  | {
      kind: "annotated";
      /** The run's annotations, in output order. */
      annotations: RecordedRunAnnotation[];
      /** Errors from outputs that produced no annotation. */
      errors: string[];
      isStale: boolean;
    }
  | {
      kind: "failed";
      /** The error message from the server or evaluator. */
      message: string;
      isStale: boolean;
    }
  | { kind: "idle" };

export function isRecordedRunStale(
  run: RecordedRun | undefined,
  currentFingerprint: string
): boolean {
  return run != null && run.fingerprint !== currentFingerprint;
}

/**
 * Derives a row's result state, checking in order: unavailable, running,
 * missing inputs, then the last run's result. Missing inputs win over an
 * earlier result because a test run now would fail.
 */
export function getRecordedRunResultState({
  run,
  missingCount,
  isUnavailable,
  currentFingerprint,
}: {
  run: RecordedRun | undefined;
  missingCount: number;
  isUnavailable: boolean;
  /** The fingerprint of the current definition and record data. */
  currentFingerprint: string;
}): RecordedRunResultState {
  if (isUnavailable) {
    return { kind: "unavailable" };
  }
  if (run?.status === "running") {
    return { kind: "running" };
  }
  if (missingCount > 0) {
    return { kind: "missing", count: missingCount };
  }
  const isStale = isRecordedRunStale(run, currentFingerprint);
  if (run?.status === "done") {
    const annotations = run.results.flatMap(({ annotation }) =>
      annotation != null ? [annotation] : []
    );
    const errors = run.results.flatMap(({ annotation, error }) =>
      annotation == null && error ? [error] : []
    );
    if (annotations.length > 0) {
      return { kind: "annotated", annotations, errors, isStale };
    }
    return {
      kind: "failed",
      message:
        errors.length > 0
          ? errors.join("\n")
          : "The evaluator returned no annotation.",
      isStale,
    };
  }
  if (run?.status === "error") {
    return { kind: "failed", message: run.message, isStale };
  }
  return { kind: "idle" };
}

/** A row with its missing-input count, latest run and result state. */
export type RecordedRunEntry = {
  row: RecordedRunRow;
  missingCount: number;
  run: RecordedRun | undefined;
  resultState: RecordedRunResultState;
};

/** Whether a test can start on this row right now. */
export function isRecordedRunEntryRunnable(entry: RecordedRunEntry): boolean {
  const { kind } = entry.resultState;
  return kind !== "unavailable" && kind !== "missing" && kind !== "running";
}

export type RecordedRunSummary = {
  tested: number;
  stale: number;
  failed: number;
  running: number;
  notTested: number;
};

/** Counts the rows in each result state, for the header summary. */
export function summarizeRecordedRuns(
  entries: readonly RecordedRunEntry[]
): RecordedRunSummary {
  const summary: RecordedRunSummary = {
    tested: 0,
    stale: 0,
    failed: 0,
    running: 0,
    notTested: 0,
  };
  for (const { resultState } of entries) {
    switch (resultState.kind) {
      case "running":
        summary.running += 1;
        break;
      case "annotated":
        if (resultState.isStale) {
          summary.stale += 1;
        } else if (resultState.errors.length > 0) {
          // Any failed output counts the record as failed.
          summary.failed += 1;
        } else {
          summary.tested += 1;
        }
        break;
      case "failed":
        if (resultState.isStale) {
          summary.stale += 1;
        } else {
          summary.failed += 1;
        }
        break;
      default:
        summary.notTested += 1;
    }
  }
  return summary;
}

/** Formats a summary like "3 tested · 1 stale · 2 not tested", omitting zeros. */
export function formatRecordedRunSummary(summary: RecordedRunSummary): string {
  const parts: string[] = [];
  if (summary.tested > 0) {
    parts.push(`${summary.tested} tested`);
  }
  if (summary.running > 0) {
    parts.push(`${summary.running} testing`);
  }
  if (summary.stale > 0) {
    parts.push(`${summary.stale} stale`);
  }
  if (summary.failed > 0) {
    parts.push(`${summary.failed} failed`);
  }
  if (summary.notTested > 0) {
    parts.push(`${summary.notTested} not tested`);
  }
  return parts.join(" · ");
}

/**
 * The bulk test button's label: "Test all N" when every row can run, otherwise
 * "Test N of M". Uses "Re-test" when every runnable row already has a result.
 */
export function formatBulkTestLabel({
  runnableCount,
  totalCount,
  isRetest,
}: {
  /** Rows that can run now. */
  runnableCount: number;
  /** All listed rows. */
  totalCount: number;
  /** Whether every runnable row already has a result. */
  isRetest: boolean;
}): string {
  const verb = isRetest ? "Re-test" : "Test";
  if (runnableCount === 0) {
    return `${verb} all`;
  }
  return runnableCount === totalCount
    ? `${verb} all ${runnableCount}`
    : `${verb} ${runnableCount} of ${totalCount}`;
}

/** How many leading characters of a hex id to show. */
export const SHORT_ID_LENGTH = 8;

/** How many trailing characters of a long non-hex id to show. */
const TRAILING_ID_LENGTH = 6;

/** The longest non-hex id that is shown whole. */
const MAX_WHOLE_ID_LENGTH = 12;

/**
 * Shortens a record id for display. Long hex ids (span and trace ids) keep
 * their first {@link SHORT_ID_LENGTH} characters. A long dataset example id
 * keeps its last {@link TRAILING_ID_LENGTH} characters after an ellipsis, as
 * `IdTruncate` does, because ids in one dataset often share a prefix and
 * differ only at the end. Other ids, such as session ids, are often readable
 * names and are returned whole.
 */
export function shortenRecordId({
  recordId,
  recordKind,
}: {
  recordId: string;
  recordKind: EvaluatorRecordKind;
}): string {
  if (/^[0-9a-f]{16,}$/i.test(recordId)) {
    return recordId.slice(0, SHORT_ID_LENGTH);
  }
  if (recordKind === "dataset" && recordId.length > MAX_WHOLE_ID_LENGTH) {
    return `…${keepLastCharacters({ value: recordId, length: TRAILING_ID_LENGTH })}`;
  }
  return recordId;
}

/**
 * Unwraps a single-key object holding a string to that string; returns other
 * values unchanged. The server wraps a span's plain-string input and output as
 * `{ "input": "…" }` and `{ "output": "…" }` when building its context.
 */
export function unwrapSingleStringValue(value: unknown): unknown {
  if (!isStringKeyedObject(value)) {
    return value;
  }
  const keys = Object.keys(value);
  if (keys.length !== 1) {
    return value;
  }
  const inner = value[keys[0] as string];
  return typeof inner === "string" ? inner : value;
}

/**
 * A one-line preview of a record's input, or its output when there is no
 * input. Chat payloads are reduced to the latest message's text.
 */
export function getContextSnippet(context: unknown): string {
  if (!isStringKeyedObject(context)) {
    return "";
  }
  return (
    toContentPreview(toReadableValue(context.input)) ??
    toContentPreview(toReadableValue(context.output)) ??
    ""
  );
}

/** Unwraps a context value and extracts the latest message from a chat payload. */
export function toReadableValue(value: unknown): unknown {
  const unwrapped = unwrapSingleStringValue(value);
  return getLatestMessageText(unwrapped) ?? unwrapped;
}

/** The last non-empty message text in a chat payload, or null if it is not one. */
function getLatestMessageText(value: unknown): string | null {
  const payload =
    typeof value === "string" && value.trimStart().startsWith("{")
      ? safelyParseJSON(value).json
      : value;
  if (!isStringKeyedObject(payload) || !Array.isArray(payload.messages)) {
    return null;
  }
  for (let index = payload.messages.length - 1; index >= 0; index--) {
    const message: unknown = payload.messages[index];
    const content = isStringKeyedObject(message) ? message.content : null;
    if (typeof content === "string" && content.trim()) {
      return content;
    }
  }
  return null;
}
