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

/** The values one record gives the evaluator, and the mapping's diagnostics. */
export type EvaluatorRecordInputs = {
  /** Values by variable name: `input`, `output`, the others, then `metadata`. */
  values: Record<string, unknown>;
  diagnostics: EvaluatorMappingDiagnostic[];
};

/**
 * Returns the slots to show as plain text when they hold a one-key string
 * object. The server wraps a recorded plain-string input or output as
 * `{ "input": "…" }`. Dataset examples are shown as written.
 */
function getUnwrappedSlotNames(
  recordKind: EvaluatorRecordKind
): readonly string[] {
  return recordKind === "dataset" ? [] : ["input", "output"];
}

/** Resolves the evaluator's inputs on one record, the way a run would. */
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
  const unwrappedSlotNames = getUnwrappedSlotNames(recordKind);
  for (const slot of getEvaluatorSlotNames(recordKind)) {
    if (slot === EVALUATOR_METADATA_SLOT || !Object.hasOwn(slotValues, slot)) {
      continue;
    }
    values[slot] = unwrappedSlotNames.includes(slot)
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
      values[diagnostic.variable] = unwrappedSlotNames.includes(diagnostic.path)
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
   * Where the value comes from: `default` (a slot's own record field),
   * `same-name` (a record field named like the variable), `mapped` (a path),
   * `text` (fixed text), or `unmapped`.
   */
  sourceKind: "default" | "same-name" | "mapped" | "text" | "unmapped";
  /** The path read on the record; null for text and for nothing. */
  path: string | null;
  /** The value as a run would send it; absent when nothing was read. */
  value?: unknown;
  hasValue: boolean;
  /** The diagnostic for this variable, used for its failure message. */
  diagnostic: EvaluatorMappingDiagnostic;
  /** True while an invalid path is being typed, so it isn't flagged yet. */
  isBeingTyped?: boolean;
};

/** Returns each declared variable's binding on one record, in declaration order. */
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
 * Shows each declared variable's source and value on one record, failing
 * variables first, followed by the record's data.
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
  recordKind: EvaluatorRecordKind;
  inputMapping: EvaluatorInputMapping;
  requiredVariables?: string[];
  /**
   * Whether the context is a placeholder because no record matches the
   * project evaluator's scope.
   */
  isSampleContext?: boolean;
  /** Title of the variables section. */
  heading?: ReactNode;
  /** Title of the record data section. */
  contextHeading?: ReactNode;
  /** Replaces the read-only record data, e.g. with an editor. */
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

/** Whether the variable would fail a run: nothing to read, or an invalid path. */
function isFailing(binding: EvaluatorVariableBinding): boolean {
  return (
    binding.status === "missing" ||
    (binding.status === "invalid" && !binding.isBeingTyped)
  );
}

/** Puts failing variables first, otherwise keeping declaration order. */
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
 * A variable's value: strings as text, other values as indented JSON. Long
 * values start folded.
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

/** The record's context with wrapped strings unwrapped and metadata ordered. */
function toReadableContext(
  context: unknown,
  recordKind: EvaluatorRecordKind
): unknown {
  if (!isStringKeyedObject(context)) {
    return context;
  }
  const readable: Record<string, unknown> = { ...context };
  for (const slot of getUnwrappedSlotNames(recordKind)) {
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
 * Orders `metadata` keys as the mapping vocabulary lists them, with other keys
 * after. The server returns ids first.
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
