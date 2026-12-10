import type {
  Completion,
  CompletionContext,
  CompletionSection,
  CompletionSource,
} from "@codemirror/autocomplete";
import type { EditorView } from "@codemirror/view";
import { css } from "@emotion/react";
import { useCallback, useMemo, useRef, useState } from "react";

import { Text } from "@phoenix/components";
import type { DSLFilterConditionValidationResult } from "@phoenix/components/filter/DSLFilterConditionField";
import { DSLFilterConditionField } from "@phoenix/components/filter/DSLFilterConditionField";
import type { EvaluatorMappingSourceState } from "@phoenix/store/evaluatorStore";
import type {
  EvaluatorInputMapping,
  EvaluatorRecordKind,
} from "@phoenix/types";

import type { MaterializedEvaluatorContext } from "./evaluatorContext";
import {
  EVALUATOR_METADATA_SLOT,
  materializeEvaluatorContext,
} from "./evaluatorContext";
import {
  buildEvaluatorContextCandidates,
  RECORD_SECTION_BY_RECORD_KIND,
} from "./evaluatorContextCompletions";
import type {
  EvaluatorPathCompletion,
  EvaluatorPathIdea,
} from "./evaluatorPathCompletions";
import {
  applyEvaluatorPathCompletion,
  CONTAINER_COMPLETION_TYPE,
  EMPTY_COMPLETION_TYPE,
  EMPTY_CONTAINER_DETAIL,
  EVALUATOR_ROOT_PATH_PATTERN,
  getEvaluatorPathCompletions,
  getEvaluatorPathSubmenuRows,
  hasEvaluatorPathMembers,
  SUBMENU_COMPLETION_TYPE,
  toEvaluatorPathCount,
  toMemberPreview,
  toWholePathValidFor,
} from "./evaluatorPathCompletions";
import { evaluatorPathFieldKeys } from "./evaluatorPathFieldKeys";
import {
  getEvaluatorPathIdeas,
  MAPPING_PATH_SYNTAX,
} from "./evaluatorPathIdeas";
import type { EvaluatorPathMenuCompletion } from "./evaluatorPathMenu";
import { matchDisplayedKey, renderPreviewPanel } from "./evaluatorPathMenu";
import { renderSubmenuPanel } from "./evaluatorPathPanel";
import { getEvaluatorPathError } from "./evaluatorPathValidation";

const NO_COMPLETIONS: Completion[] = [];
const EMPTY_SOURCE: Record<string, unknown> = {};

/**
 * A path is written against the context the server builds, not against what
 * the mapping in progress makes of it, so the tree this field completes from
 * is the one every slot still falls back to.
 */
const UNMAPPED: EvaluatorInputMapping = { pathMapping: {}, literalMapping: {} };

const METADATA_PREFIX = `${EVALUATOR_METADATA_SLOT}.`;

/**
 * The record's own names all read from `metadata`, so their group says so once
 * and each row shows the name alone; accepting one still writes the whole
 * path.
 */
const METADATA_SECTION_BY_RECORD_KIND: Record<
  MaterializedEvaluatorContext["recordKind"],
  CompletionSection
> = {
  dataset: {
    ...RECORD_SECTION_BY_RECORD_KIND.dataset,
    name: "From example metadata",
  },
  span: { ...RECORD_SECTION_BY_RECORD_KIND.span, name: "From span metadata" },
  trace: {
    ...RECORD_SECTION_BY_RECORD_KIND.trace,
    name: "From trace metadata",
  },
  session: {
    ...RECORD_SECTION_BY_RECORD_KIND.session,
    name: "From session metadata",
  },
};

const evaluatorPathFieldCSS = css`
  /* The field carries no leading glyph, so the indent its slot would have
     given the text has to come from the editor itself */
  .cm-editor {
    padding-left: var(--global-dimension-size-100);
  }
  .cm-placeholder {
    color: var(--global-text-color-500);
  }
`;

/**
 * The path one evaluator input is read from, typed against the evaluation
 * context the evaluator runs on.
 *
 * The top level is what the evaluator receives — `input`, `output`, `metadata`
 * — with everything the record supplies offered beside them as the
 * `metadata.…` paths that read it, so typing `latency` finds `latency_ms`
 * without knowing where it sits. Each `.` after that opens the next level with
 * the value every field holds on it, so a path is drilled rather than
 * remembered. Left empty, the field shows what the variable reads instead.
 * A path that does not parse is flagged once the field is left; one that
 * reads nothing is flagged only once a record has been sampled to read it
 * against, so the saved mapping is not marked wrong while the records load.
 */
export function EvaluatorPathField({
  value,
  onChange,
  isInvalid,
  errorMessage,
  ariaLabel,
  evaluatorMappingSource,
  recordKind,
  placeholder,
  onFocusChange,
}: {
  value: string;
  onChange: (value: string) => void;
  /** Set by the form rather than by the path itself. */
  isInvalid: boolean;
  errorMessage?: string;
  ariaLabel: string;
  evaluatorMappingSource: EvaluatorMappingSourceState;
  recordKind: EvaluatorRecordKind;
  /** What the variable reads while the field is empty. */
  placeholder: string;
  onFocusChange?: (isFocused: boolean) => void;
}) {
  // CodeMirror is reconfigured whenever these change identity, which discards
  // the open dropdown, so they are memoized rather than left to the compiler.
  // This only stops churn; a reconfigure the data genuinely earned is what
  // DSLFilterConditionField re-opens the dropdown after.
  const evaluationContext = useMemo(
    () =>
      materializeEvaluatorContext({
        recordKind,
        evaluatorMappingSource,
        inputMapping: UNMAPPED,
      }),
    [recordKind, evaluatorMappingSource]
  );
  const mappingSource =
    evaluationContext === null
      ? EMPTY_SOURCE
      : (evaluatorMappingSource.source as Record<string, unknown>);
  const hasSampledRecord = evaluationContext?.hasSampledRecord ?? false;
  const rootCandidates = useMemo(
    (): EvaluatorPathCompletion[] =>
      evaluationContext === null
        ? []
        : buildEvaluatorContextCandidates(evaluationContext).map(
            (candidate) => {
              const drills = hasEvaluatorPathMembers(candidate.value);
              // A count says what a container holds better than a type
              // does, but only where the row would have previewed it.
              const count =
                candidate.detail !== "" &&
                candidate.detail === toMemberPreview(candidate.value)
                  ? toEvaluatorPathCount(candidate.value)
                  : null;
              const isEmpty = count?.value === 0;
              const isMetadataName =
                candidate.isNested &&
                candidate.label.startsWith(METADATA_PREFIX);
              return {
                key: candidate.label,
                path: candidate.label,
                detail:
                  count === null
                    ? candidate.detail
                    : isEmpty
                      ? EMPTY_CONTAINER_DETAIL
                      : "",
                section: isMetadataName
                  ? METADATA_SECTION_BY_RECORD_KIND[
                      evaluationContext.recordKind
                    ]
                  : candidate.section,
                boost: candidate.boost,
                type: drills
                  ? SUBMENU_COMPLETION_TYPE
                  : isEmpty
                    ? EMPTY_COMPLETION_TYPE
                    : candidate.type === CONTAINER_COMPLETION_TYPE
                      ? "variable"
                      : candidate.type,
                // A row that holds more opens its level beside it, so what it
                // is heads that panel instead of being the panel.
                ...(candidate.info
                  ? drills
                    ? { note: candidate.info }
                    : { info: candidate.info }
                  : {}),
                ...(count !== null && !isEmpty ? { count } : {}),
                ...(isMetadataName
                  ? {
                      displayKey: candidate.label.slice(METADATA_PREFIX.length),
                    }
                  : {}),
                drills,
              };
            }
          ),
    [evaluationContext]
  );
  const completionSources = useMemo(
    () => [
      createEvaluatorPathCompletionSource({
        source: mappingSource,
        rootCandidates,
        getIdeas: (containerPath) =>
          getEvaluatorPathIdeas({
            recordKind,
            source: mappingSource,
            containerPath,
            syntax: MAPPING_PATH_SYNTAX,
          }),
      }),
    ],
    [mappingSource, rootCandidates, recordKind]
  );

  // Read through a ref so focusing does not re-run validation; leaving does.
  const isFocusedRef = useRef(false);
  const [blurCount, setBlurCount] = useState(0);
  const handleFocusChange = useCallback(
    (isFocused: boolean) => {
      isFocusedRef.current = isFocused;
      if (!isFocused) {
        setBlurCount((count) => count + 1);
      }
      onFocusChange?.(isFocused);
    },
    [onFocusChange]
  );

  const validatePath = useCallback(
    async (path: string): Promise<DSLFilterConditionValidationResult> => {
      if (isInvalid) {
        return { isValid: false, errorMessage };
      }
      const error = getEvaluatorPathError({
        source: mappingSource,
        path,
        hasSampledRecord,
      });
      // A path still being typed is not yet one the server would reject.
      if (
        error === null ||
        (error.status === "invalid" && isFocusedRef.current)
      ) {
        return { isValid: true };
      }
      return { isValid: false, errorMessage: error.errorMessage };
    },
    [mappingSource, hasSampledRecord, isInvalid, errorMessage]
  );

  const getErrorRange = useCallback(
    (path: string) =>
      getEvaluatorPathError({ source: mappingSource, path, hasSampledRecord })
        ?.range ?? null,
    [mappingSource, hasSampledRecord]
  );

  // DSLFilterConditionField treats a blank path as valid, so it never shows
  // the form's required error.
  return (
    <>
      <DSLFilterConditionField
        className="evaluator-path-field"
        css={evaluatorPathFieldCSS}
        aria-label={ariaLabel}
        subjectLabel="path"
        leadingVisual={null}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        completions={NO_COMPLETIONS}
        completionSources={completionSources}
        extensions={evaluatorPathFieldKeys}
        selectOnOpen
        validateCondition={validatePath}
        validationRetryKey={blurCount}
        onFocusChange={handleFocusChange}
        getErrorRange={getErrorRange}
        // The field holds the stored path itself, so there is no separate
        // applied value for a settled path to publish.
        onValidCondition={noop}
      />
      {isInvalid && errorMessage ? (
        <Text size="XS" color="danger">
          {errorMessage}
        </Text>
      ) : null}
    </>
  );
}

function noop() {}

/**
 * Offers the level of the evaluation context the cursor sits in.
 *
 * Accepting a row rewrites the whole path rather than the name under the
 * cursor: a row carries a whole path, and a key that dot notation cannot
 * express is written as a subscript, so the separator the user typed is part
 * of what the row replaces.
 */
function createEvaluatorPathCompletionSource({
  source,
  rootCandidates,
  getIdeas,
}: {
  source: Record<string, unknown>;
  rootCandidates: readonly EvaluatorPathCompletion[];
  getIdeas: (containerPath: string) => readonly EvaluatorPathIdea[];
}): CompletionSource {
  return (context: CompletionContext) => {
    const result = getEvaluatorPathCompletions({
      source,
      rootCandidates,
      getIdeas,
      textBeforeCursor: context.state.doc.sliceString(0, context.pos),
      isExplicit: context.explicit,
    });
    if (result === null) {
      return null;
    }
    const { view } = context;
    return {
      from: result.from,
      options: result.completions.map(
        (completion): EvaluatorPathMenuCompletion => {
          const info = toCompletionInfo({ completion, view, source, getIdeas });
          return {
            label: completion.key,
            ...(completion.displayKey !== undefined
              ? { displayLabel: completion.displayKey }
              : {}),
            ...(completion.detail ? { detail: completion.detail } : {}),
            ...(info !== undefined ? { info } : {}),
            type: completion.type ?? "property",
            ...(completion.boost != null ? { boost: completion.boost } : {}),
            section: completion.section,
            apply: applyEvaluatorPathCompletion(completion),
            ...(completion.count ? { count: completion.count } : {}),
            drills: completion.drills ?? false,
          };
        }
      ),
      getMatch: matchDisplayedKey,
      ...(result.containerPath === ""
        ? {
            // Only the tree's own paths keep the menu open past a dot; an
            // idea's dot leads into a level of its own.
            validFor: toWholePathValidFor({
              pattern: EVALUATOR_ROOT_PATH_PATTERN,
              labels: rootCandidates.map((candidate) => candidate.key),
            }),
          }
        : {}),
    };
  };
}

/**
 * What opens beside a highlighted row: the level below one that holds more,
 * or a longer look at the value one reads.
 */
function toCompletionInfo({
  completion,
  view,
  source,
  getIdeas,
}: {
  completion: EvaluatorPathCompletion;
  view: EditorView | undefined;
  source: Record<string, unknown>;
  getIdeas: (containerPath: string) => readonly EvaluatorPathIdea[];
}): Completion["info"] {
  if (completion.drills && view !== undefined) {
    return () =>
      renderSubmenuPanel({
        view,
        path: completion.path,
        note: completion.note,
        getRows: (path) =>
          getEvaluatorPathSubmenuRows({ source, getIdeas, path }),
      });
  }
  if (completion.info || completion.note) {
    return () =>
      renderPreviewPanel({ preview: completion.info, note: completion.note });
  }
  return undefined;
}
