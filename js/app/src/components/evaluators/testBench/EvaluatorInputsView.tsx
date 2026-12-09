import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { useMemo, useState } from "react";

import { Alert, Button, Icon, Icons, Text, Token } from "@phoenix/components";
import {
  JSONViewBody,
  JSONViewProvider,
  JSONViewToolbar,
} from "@phoenix/components/code";
import { EmptyState, EmptyStateGraphic } from "@phoenix/components/core/empty";
import { getEvaluatorMetadataEntries } from "@phoenix/components/evaluators/evaluatorBoundVariables";
import {
  EVALUATOR_METADATA_SLOT,
  getEvaluatorRecordNoun,
  materializeEvaluatorContext,
} from "@phoenix/components/evaluators/evaluatorContext";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import {
  type EvaluatorMappingDiagnostic,
  formatMissingBindingMessage,
  getRecordMappingDiagnostics,
} from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";
import { resolveEvaluatorPath } from "@phoenix/components/evaluators/evaluatorPathCompletions";
import {
  getEvaluatorSlotNames,
  isEvaluatorSlotName,
} from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import { unwrapSingleStringValue } from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import { hasEvaluatorMappingSourceShape } from "@phoenix/components/evaluators/testBench/useEvaluatorMappingSourceBoundToRow";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorMappingSourceState } from "@phoenix/store/evaluatorStore";
import type {
  EvaluatorInputMapping,
  EvaluatorRecordKind,
} from "@phoenix/types";
import { isStringKeyedObject } from "@phoenix/typeUtils";

/** What one record hands the evaluator, and what in the mapping could not bind. */
export type EvaluatorRecordInputs = {
  /**
   * The value under each variable name, in reading order: `input` and
   * `output`, the authored variables, then `metadata`, which fans out into
   * the most rows and so goes last.
   */
  values: Record<string, unknown>;
  diagnostics: EvaluatorMappingDiagnostic[];
};

const LEADING_SLOT_NAMES: readonly string[] = ["input", "output"];

/**
 * Resolves the evaluator's inputs against one record the way a run would:
 * the slot fallbacks, the `metadata` key, and the path resolver all come from
 * the shared materialization rather than being re-derived here.
 */
export function getEvaluatorRecordInputs({
  context,
  recordKind,
  inputMapping,
  declaredVariables,
  requiredVariables,
}: {
  context: unknown;
  recordKind: EvaluatorRecordKind;
  inputMapping: EvaluatorInputMapping;
  declaredVariables: readonly string[];
  requiredVariables?: readonly string[];
}): EvaluatorRecordInputs {
  const diagnostics = getRecordMappingDiagnostics({
    context,
    inputMapping,
    declaredVariables,
    requiredVariables,
  });
  const evaluationContext = hasEvaluatorMappingSourceShape<EvaluatorRecordKind>(
    context
  )
    ? materializeEvaluatorContext({
        recordKind,
        // The shape guard cannot tie `source` to `recordKind`; the row's
        // context is built for the row's own record kind.
        evaluatorMappingSource: {
          recordKind,
          source: context,
        } as EvaluatorMappingSourceState,
        inputMapping,
      })
    : null;
  const slotValues = evaluationContext?.values ?? {};
  const source = isStringKeyedObject(context) ? context : {};
  const values: Record<string, unknown> = {};
  // The server wraps a plain-string input or output as `{ "input": "…" }`;
  // a row named `input.input` would send the author after a key that is
  // not theirs to map, so the two slots read as the text they hold.
  for (const slot of getEvaluatorSlotNames(recordKind)) {
    if (slot === EVALUATOR_METADATA_SLOT || !Object.hasOwn(slotValues, slot)) {
      continue;
    }
    values[slot] = LEADING_SLOT_NAMES.includes(slot)
      ? unwrapSingleStringValue(slotValues[slot])
      : slotValues[slot];
  }
  for (const diagnostic of diagnostics) {
    if (
      isEvaluatorSlotName({ name: diagnostic.variable, recordKind }) ||
      diagnostic.status !== "resolved"
    ) {
      continue;
    }
    if (diagnostic.source === "literal") {
      values[diagnostic.variable] =
        inputMapping.literalMapping[diagnostic.variable];
    } else if (diagnostic.source === "context") {
      values[diagnostic.variable] = source[diagnostic.variable];
    } else {
      const resolution = resolveEvaluatorPath({
        source,
        path: diagnostic.path,
      });
      const resolved =
        resolution.status === "resolved" ? resolution.value : undefined;
      values[diagnostic.variable] = LEADING_SLOT_NAMES.includes(diagnostic.path)
        ? unwrapSingleStringValue(resolved)
        : resolved;
    }
  }
  if (Object.hasOwn(slotValues, EVALUATOR_METADATA_SLOT)) {
    values[EVALUATOR_METADATA_SLOT] = orderMetadataForReading(
      slotValues[EVALUATOR_METADATA_SLOT],
      recordKind
    );
  }
  return { values, diagnostics };
}

/** One declared variable: where it reads from, and what it read here. */
export type EvaluatorVariableBinding = {
  variable: string;
  status: EvaluatorMappingDiagnostic["status"];
  /**
   * `default` is a slot reading the record field of its own name, `same-name`
   * an authored variable doing the same, `mapped` a path the author wrote,
   * `text` saved text, and `unmapped` nothing at all.
   */
  sourceKind: "default" | "same-name" | "mapped" | "text" | "unmapped";
  /** The path read on the record; null for text and for nothing. */
  path: string | null;
  /** The value as a run would send it; absent when nothing was read. */
  value?: unknown;
  hasValue: boolean;
  /** What the binding check said, for the shared wording of a failure. */
  diagnostic: EvaluatorMappingDiagnostic;
  /**
   * A path that does not parse while its field has focus is still being
   * typed, so it is shown without a verdict rather than flagged.
   */
  isBeingTyped?: boolean;
};

/**
 * Each declared variable against one record, in declaration order: the
 * diagnostics say whether it binds, the record inputs say to what.
 */
export function getEvaluatorVariableBindings({
  inputs,
  recordKind,
}: {
  inputs: EvaluatorRecordInputs;
  recordKind: EvaluatorRecordKind;
}): EvaluatorVariableBinding[] {
  const { values, diagnostics } = inputs;
  return diagnostics.map((diagnostic): EvaluatorVariableBinding => {
    const { variable, status, source } = diagnostic;
    const hasValue = Object.hasOwn(values, variable);
    const value = values[variable];
    const shared = { variable, status, value, hasValue, diagnostic };
    if (source === "literal") {
      return { ...shared, sourceKind: "text", path: null };
    }
    if (source === "path") {
      return { ...shared, sourceKind: "mapped", path: diagnostic.path };
    }
    const isUnmapped = status === "missing" || status === "optional-missing";
    return {
      ...shared,
      sourceKind: isEvaluatorSlotName({ name: variable, recordKind })
        ? "default"
        : isUnmapped
          ? "unmapped"
          : "same-name",
      path: isUnmapped ? null : variable,
    };
  });
}

type BindingStatus = {
  label: string;
  icon: ReactNode;
  color: "success" | "danger" | "warning" | "default";
};

function getBindingStatus(
  binding: EvaluatorVariableBinding,
  recordKind: EvaluatorRecordKind
): BindingStatus | null {
  if (binding.isBeingTyped) {
    return null;
  }
  if (binding.status === "invalid") {
    return {
      label: "Not a valid path",
      icon: <Icons.CloseCircle />,
      color: "danger",
    };
  }
  if (binding.status === "missing") {
    return {
      label:
        binding.sourceKind === "mapped"
          ? `Not on this ${getEvaluatorRecordNoun(recordKind)}`
          : "Not mapped",
      icon: <Icons.CloseCircle />,
      color: "danger",
    };
  }
  if (binding.status === "optional-missing") {
    return {
      label: "Empty, optional",
      icon: <Icons.AlertCircle />,
      color: "default",
    };
  }
  if (binding.status === "unverified") {
    return {
      label: "Checked at run",
      icon: <Icons.AlertTriangle />,
      color: "warning",
    };
  }
  return {
    label: "Resolved",
    icon: <Icons.CheckmarkCircle />,
    color: "success",
  };
}

const SOURCE_TOKEN: Partial<
  Record<EvaluatorVariableBinding["sourceKind"], string>
> = {
  default: "default",
  "same-name": "same name",
  text: "text",
};

/**
 * The evaluator's inputs for one record, a row per declared variable: the
 * variable and whether it binds, then where it reads from and what it read.
 * A variable that fails the run says why in its own row, and those rows come
 * first so the mapping's to-do is read before what already works. The
 * record's whole context follows, always open, as the span page's attributes
 * table: its keys are the paths a variable can be mapped to.
 */
export function EvaluatorInputsView({
  context,
  recordKind,
  inputMapping,
  requiredVariables,
  isSampleContext = false,
  heading,
  contextHeading,
  recordDataView,
}: {
  context: unknown;
  /** The kind of record the row holds; the same word its prose uses. */
  recordKind: EvaluatorRecordKind;
  inputMapping: EvaluatorInputMapping;
  requiredVariables?: string[];
  /**
   * Whether the context is a placeholder because no record matches the
   * project evaluator's scope.
   */
  isSampleContext?: boolean;
  /** The variables section's title. */
  heading?: ReactNode;
  /** The record data section's title, rendered on its toolbar's row. */
  contextHeading?: ReactNode;
  /**
   * Shown in place of the read-only view of the record's data, for a record
   * the author edits rather than browses.
   */
  recordDataView?: ReactNode;
}) {
  const declaredVariables = useEvaluatorInputVariables();
  const inputs = getEvaluatorRecordInputs({
    context,
    recordKind,
    inputMapping,
    declaredVariables,
    requiredVariables,
  });
  const focusedMappingVariable = useEvaluatorStore(
    (state) => state.focusedMappingVariable ?? null
  );
  const bindings = sortFailingFirst(
    getEvaluatorVariableBindings({ inputs, recordKind }).map((binding) => ({
      ...binding,
      isBeingTyped:
        binding.status === "invalid" &&
        binding.variable === focusedMappingVariable,
    }))
  );
  const isPromptEvaluator = useEvaluatorStore(
    (state) => state.evaluator.kind === "LLM"
  );
  const readableContext = useMemo(
    () => toReadableContext(context, recordKind),
    [context, recordKind]
  );
  const recordNoun = getEvaluatorRecordNoun(recordKind);
  return (
    <div css={inputsViewCSS} data-testid="evaluator-inputs-view">
      <section className="inputs-view__section" aria-label="Variables">
        {heading}
        {isSampleContext ? (
          <Alert variant="info" title={`Standard ${recordNoun} fields`}>
            No matching {recordNoun} yet; values are empty.
          </Alert>
        ) : null}
        {bindings.length > 0 ? (
          <ul className="inputs-view__list">
            {bindings.map((binding) => (
              <EvaluatorVariableBindingItem
                key={binding.variable}
                binding={binding}
                recordKind={recordKind}
              />
            ))}
          </ul>
        ) : (
          <div className="inputs-view__empty">
            <EmptyState
              graphic={<EmptyStateGraphic variant="genericAdd" />}
              title="No variables"
              description={
                isPromptEvaluator
                  ? `Use a variable in the prompt to pass the evaluator data from this ${recordNoun}.`
                  : `Add a parameter to the evaluator's function to pass it data from this ${recordNoun}.`
              }
            />
          </div>
        )}
      </section>
      {recordDataView ?? (
        <JSONViewProvider
          value={readableContext}
          defaultMode="table"
          indexNotation="dot"
        >
          <section
            className="inputs-view__section"
            aria-label={`${recordNoun} data`}
          >
            <div className="inputs-view__context-header">
              {contextHeading}
              <JSONViewToolbar
                searchPlaceholder={`Search ${recordNoun} data`}
              />
            </div>
            <div className="inputs-view__table">
              <JSONViewBody
                emptyMessage={`Nothing recorded on this ${recordNoun}`}
                noResultsMessage="No matching keys"
              />
            </div>
          </section>
        </JSONViewProvider>
      )}
    </div>
  );
}

/**
 * Whether the variable fails the run as it stands: nothing to read, or a
 * path the server rejects that is not still being typed.
 */
function isFailing(binding: EvaluatorVariableBinding): boolean {
  return (
    binding.status === "missing" ||
    (binding.status === "invalid" && !binding.isBeingTyped)
  );
}

/** The variables that fail the run first; otherwise declaration order. */
function sortFailingFirst(
  bindings: EvaluatorVariableBinding[]
): EvaluatorVariableBinding[] {
  const fails = (binding: EvaluatorVariableBinding) =>
    isFailing(binding) ? 0 : 1;
  return [...bindings].sort((a, b) => fails(a) - fails(b));
}

function EvaluatorVariableBindingItem({
  binding,
  recordKind,
}: {
  binding: EvaluatorVariableBinding;
  recordKind: EvaluatorRecordKind;
}) {
  const status = getBindingStatus(binding, recordKind);
  const isMissing = binding.status === "missing";
  const token = SOURCE_TOKEN[binding.sourceKind];
  return (
    <li
      className="inputs-view__item"
      data-status={binding.isBeingTyped ? "typing" : binding.status}
      data-failing={isFailing(binding) || undefined}
    >
      <div className="inputs-view__name">
        <code className="inputs-view__variable">{`{{${binding.variable}}}`}</code>
        {status ? (
          <span className="inputs-view__status" data-color={status.color}>
            <Icon svg={status.icon} />
            {status.label}
          </span>
        ) : null}
      </div>
      <div className="inputs-view__detail">
        {binding.sourceKind === "unmapped" ? (
          <Text size="XS" color="text-500">
            {`Nothing on the ${getEvaluatorRecordNoun(recordKind)} is named ${binding.variable}`}
          </Text>
        ) : (
          <span className="inputs-view__source">
            {binding.path != null ? (
              <>
                <span>from</span>
                <code>{binding.path}</code>
              </>
            ) : (
              <span>saved text</span>
            )}
            {token ? <Token size="S">{token}</Token> : null}
          </span>
        )}
        {isMissing && binding.sourceKind === "mapped" ? (
          <Text size="XS" color="danger">
            {formatMissingBindingMessage({
              diagnostic: binding.diagnostic,
              recordKind,
            })}
          </Text>
        ) : null}
        {binding.status === "invalid" && !binding.isBeingTyped ? (
          <Text size="XS" color="danger">
            {`${binding.path} is not a valid path`}
          </Text>
        ) : null}
        {binding.status === "unverified" ? (
          <Text size="XS" color="text-500">
            {`${binding.path} is checked when the evaluator runs`}
          </Text>
        ) : null}
        {binding.hasValue ? <BindingValue value={binding.value} /> : null}
      </div>
    </li>
  );
}

/** Past this many characters or lines a value starts folded. */
const FOLDED_VALUE_MAX_CHARACTERS = 280;
const FOLDED_VALUE_MAX_LINES = 4;

/**
 * A variable's value: text as it reads, anything with structure as indented
 * JSON. A long one starts folded to a few lines so one variable cannot push
 * the rest out of the inspector.
 */
function BindingValue({ value }: { value: unknown }) {
  const isText = typeof value === "string";
  const text = isText
    ? value
    : (JSON.stringify(value, null, 2) ?? String(value));
  const isLong =
    text.length > FOLDED_VALUE_MAX_CHARACTERS ||
    text.split("\n").length > FOLDED_VALUE_MAX_LINES;
  const [isExpanded, setIsExpanded] = useState(false);
  return (
    <div className="inputs-view__value-wrap">
      <p
        className="inputs-view__value"
        data-format={isText ? "text" : "json"}
        data-folded={isLong && !isExpanded}
      >
        {text}
      </p>
      {isLong ? (
        <Button
          size="S"
          variant="quiet"
          onPress={() => setIsExpanded(!isExpanded)}
        >
          {isExpanded ? "Show less" : "Show all"}
        </Button>
      ) : null}
    </div>
  );
}

/**
 * The record's context as the mapping reads it: a plain-text input or output
 * the server wrapped as `{ "input": "…" }` shown as its text, since the path
 * that reads that text is the slot's own name, and metadata in reading order.
 */
function toReadableContext(
  context: unknown,
  recordKind: EvaluatorRecordKind
): unknown {
  if (!isStringKeyedObject(context)) {
    return context;
  }
  const readable: Record<string, unknown> = { ...context };
  for (const slot of LEADING_SLOT_NAMES) {
    if (Object.hasOwn(readable, slot)) {
      readable[slot] = unwrapSingleStringValue(readable[slot]);
    }
  }
  if (Object.hasOwn(readable, EVALUATOR_METADATA_SLOT)) {
    readable[EVALUATOR_METADATA_SLOT] = orderMetadataForReading(
      readable[EVALUATOR_METADATA_SLOT],
      recordKind
    );
  }
  return readable;
}

const inputsViewCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-300);
  min-width: 0;
  .inputs-view__section {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-100);
    min-width: 0;
  }
  .inputs-view__list {
    margin: 0;
    padding: 0;
    list-style: none;
    border: 1px solid var(--global-border-color-default);
    border-radius: var(--global-rounding-small);
  }
  .inputs-view__empty {
    padding: var(--global-dimension-size-300) var(--global-dimension-size-200);
  }
  .inputs-view__item {
    display: grid;
    grid-template-columns: minmax(120px, 1fr) minmax(0, 3fr);
    gap: var(--global-dimension-size-200);
    padding: var(--global-dimension-size-150) var(--global-dimension-size-200);
    &:not(:last-child) {
      border-bottom: 1px solid var(--global-border-color-default);
    }
    // A variable that fails the run is marked at the edge of its row, so the
    // rows that need the author read apart at a glance.
    &[data-failing] {
      box-shadow: inset 2px 0 0 var(--global-color-danger);
    }
  }
  .inputs-view__name,
  .inputs-view__detail {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--global-dimension-size-75);
    min-width: 0;
  }
  .inputs-view__variable,
  .inputs-view__source code {
    font-family: var(--global-font-family-code, monospace);
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-900);
    overflow-wrap: anywhere;
  }
  .inputs-view__variable {
    font-weight: 600;
  }
  .inputs-view__status {
    display: inline-flex;
    align-items: center;
    gap: var(--global-dimension-size-50);
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-500);
    &[data-color="success"] {
      color: var(--global-color-success);
    }
    &[data-color="danger"] {
      color: var(--global-color-danger);
    }
    &[data-color="warning"] {
      color: var(--global-color-warning);
    }
  }
  .inputs-view__source {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--global-dimension-size-75);
    font-size: var(--global-font-size-xs);
    color: var(--global-text-color-500);
  }
  .inputs-view__value-wrap {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--global-dimension-size-50);
    width: 100%;
    min-width: 0;
  }
  .inputs-view__value {
    margin: 0;
    font-size: var(--global-font-size-s);
    line-height: var(--global-line-height-s);
    color: var(--global-text-color-900);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    &[data-format="json"] {
      font-family: var(--global-font-family-code, monospace);
      font-size: var(--global-font-size-xs);
      line-height: var(--global-line-height-xs);
    }
    &[data-folded="true"] {
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: ${FOLDED_VALUE_MAX_LINES};
      overflow: hidden;
    }
  }
  .inputs-view__context-header {
    display: flex;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    gap: var(--global-dimension-size-200);
    flex-wrap: wrap;
  }
  .inputs-view__table {
    border: 1px solid var(--global-border-color-default);
    border-radius: var(--global-rounding-small);
    overflow: hidden;
    min-width: 0;
  }
`;

/**
 * The server hands `metadata` back with its ids first. A prompt author reads
 * for attributes and status, so the table lists keys in the order the mapping
 * vocabulary names them, with whatever the vocabulary does not name kept
 * after them.
 */
function orderMetadataForReading(
  value: unknown,
  recordKind: EvaluatorRecordKind
): unknown {
  if (!isStringKeyedObject(value)) {
    return value;
  }
  const ordered: Record<string, unknown> = {};
  for (const { name } of getEvaluatorMetadataEntries(recordKind)) {
    if (Object.hasOwn(value, name)) {
      ordered[name] = value[name];
    }
  }
  for (const [key, entry] of Object.entries(value)) {
    if (!Object.hasOwn(ordered, key)) {
      ordered[key] = entry;
    }
  }
  return ordered;
}
