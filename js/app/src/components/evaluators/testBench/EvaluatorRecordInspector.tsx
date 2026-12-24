import { css } from "@emotion/react";
import upperFirst from "lodash/upperFirst";
import type { ReactNode } from "react";

import {
  Alert,
  Button,
  ExternalLink,
  Flex,
  IDBadge,
  Heading,
  Icon,
  Icons,
  Skeleton,
  Text,
  Token,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  TriggerWrap,
  truncateSingleCSS,
} from "@phoenix/components";
import { ProgressCircle } from "@phoenix/components/core/progress/ProgressCircle";
import { getEvaluatorRecordNoun } from "@phoenix/components/evaluators/evaluatorContext";
import { AnnotationPreviewPopoverButton } from "@phoenix/components/evaluators/EvaluatorOutputPreview";
import {
  getRowTestBlocker,
  OutputErrorsNote,
  StaleNote,
} from "@phoenix/components/evaluators/testBench/EvaluatorRecordTable";
import {
  type RecordedRunEntry,
  getRecordedRunResultState,
  type RecordedRunResultState,
  shortenRecordId,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import { LatencyText } from "@phoenix/components/trace/LatencyText";
import type { EvaluatorRecordKind } from "@phoenix/types";
import { prependBasename } from "@phoenix/utils/routingUtils";
import { formatElapsedShort } from "@phoenix/utils/timeFormatUtils";

/**
 * Shows the focused record: its name, last test result and a Test button,
 * then the caller's details, such as resolved variables and the record's data.
 */
export function EvaluatorRecordInspector({
  entry,
  recordKind,
  recordToken,
  details,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  recordKind: EvaluatorRecordKind;
  /** A token showing the record's kind, before its name. */
  recordToken: ReactNode;
  /** The record's details, shown below the header. */
  details: ReactNode;
  isRunnable: boolean;
  /** Why no test can run; shown on the disabled Test button. */
  runBlocker: string | null;
  onRun: () => void;
}) {
  const recordNoun = getEvaluatorRecordNoun(recordKind);
  const { row, run, resultState } = entry;
  // Includes a re-test in progress, so the label doesn't change mid-run.
  const hasResult =
    run != null && (run.status !== "running" || run.previous != null);
  const testBlocker = getRowTestBlocker({
    entry,
    recordKind,
    isRunnable,
    runBlocker,
  });
  return (
    <section
      css={inspectorCSS}
      aria-label={`Selected ${recordNoun}`}
      data-testid="evaluator-record-inspector"
    >
      <header className="record-inspector__header">
        <div className="record-inspector__record">
          <div className="record-inspector__title">
            {recordToken}
            <span className="record-inspector__name" title={row.name}>
              {row.name}
            </span>
            {row.isSample ? <Token size="S">Sample</Token> : null}
            {/* Sessions are named by their id; don't show it twice. */}
            {!row.isSample && row.recordId !== row.name ? (
              <span className="record-inspector__id">
                <IDBadge
                  id={row.recordId}
                  label={shortenRecordId({
                    recordId: row.recordId,
                    recordKind,
                  })}
                  variant="quiet"
                  tooltipText={`Copy ${upperFirst(recordNoun)} ID`}
                />
              </span>
            ) : null}
          </div>
          {row.isSample ? null : (
            <span className="record-inspector__meta">
              {row.startTime ? (
                <span>{formatElapsedShort({ since: row.startTime })} ago</span>
              ) : null}
              {row.latencyMs != null ? (
                <LatencyText latencyMs={row.latencyMs} size="XS" />
              ) : null}
            </span>
          )}
        </div>
        <div className="record-inspector__actions">
          <LastTestResult entry={entry} />
          {/* A new tab bypasses the router, so the app path needs the
              basename. */}
          {row.href ? (
            <ExternalLink href={prependBasename(row.href)}>
              Open {recordNoun}
            </ExternalLink>
          ) : null}
          <TestButton
            recordNoun={recordNoun}
            isRunning={resultState.kind === "running"}
            isRetest={hasResult}
            blocker={testBlocker}
            onRun={onRun}
          />
        </div>
      </header>
      <div className="record-inspector__body">
        {row.unavailableReason ? (
          <Alert variant="warning" title="No evaluation context">
            {row.unavailableReason}
          </Alert>
        ) : (
          <div className="record-inspector__sections">{details}</div>
        )}
      </div>
    </section>
  );
}

/** Tests the focused record. */
function TestButton({
  recordNoun,
  isRunning,
  isRetest,
  blocker,
  onRun,
}: {
  recordNoun: string;
  isRunning: boolean;
  isRetest: boolean;
  blocker: string | null;
  onRun: () => void;
}) {
  const button = (
    <Button
      size="S"
      variant="primary"
      leadingVisual={
        // A spinner rather than a "Testing…" label keeps the button's width.
        isRunning ? (
          <ProgressCircle isIndeterminate size="S" aria-label="Testing" />
        ) : (
          <Icon svg={isRetest ? <Icons.Refresh /> : <Icons.Play />} />
        )
      }
      isDisabled={blocker != null || isRunning}
      onPress={onRun}
      aria-label={isRetest ? "Re-test" : "Test"}
    >
      {/* Both labels share a grid cell with one hidden, so the button is
          always as wide as "Re-test". */}
      <span className="record-inspector__test-label" aria-hidden>
        <span data-active={!isRetest}>Test</span>
        <span data-active={isRetest}>Re-test</span>
      </span>
    </Button>
  );
  if (blocker == null) {
    return button;
  }
  return (
    <TooltipTrigger delay={300}>
      <TriggerWrap>{button}</TriggerWrap>
      <Tooltip placement="bottom">
        <TooltipArrow />
        {blocker}. Nothing runs on this {recordNoun} until then.
      </Tooltip>
    </TooltipTrigger>
  );
}

/**
 * The record's last test result: annotation chips, or "Error" with the message
 * on hover. While a test runs, a skeleton keeps the space: sized to the hidden
 * previous result on a re-test, or to a typical chip on a first test. Renders
 * nothing before the first test.
 */
function LastTestResult({ entry }: { entry: RecordedRunEntry }) {
  const { resultState: state, run } = entry;
  if (state.kind === "running") {
    const previous =
      run?.status === "running" && run.previous
        ? getRecordedRunResultState({
            run: run.previous,
            missingCount: 0,
            isUnavailable: false,
            currentFingerprint: run.previous.fingerprint,
          })
        : null;
    return (
      <div
        className="record-inspector__last-result"
        aria-label="Last test result"
        aria-busy
      >
        {previous?.kind === "annotated" || previous?.kind === "failed" ? (
          <span className="record-inspector__last-result-placeholder">
            <span aria-hidden className="record-inspector__last-result-held">
              <LastTestResultValue state={previous} />
            </span>
            <Skeleton
              className="record-inspector__last-result-skeleton"
              height={CHIP_HEIGHT}
              borderRadius="small"
            />
          </span>
        ) : (
          <Skeleton
            width={FIRST_RESULT_SKELETON_WIDTH}
            height={CHIP_HEIGHT}
            borderRadius="small"
          />
        )}
      </div>
    );
  }
  if (state.kind !== "annotated" && state.kind !== "failed") {
    return null;
  }
  return (
    <div
      className="record-inspector__last-result"
      data-stale={state.isStale}
      aria-label="Last test result"
    >
      <LastTestResultValue state={state} />
      {state.isStale ? <StaleNote /> : null}
    </div>
  );
}

/** A compact chip's pill height, excluding the button's padding. */
const CHIP_HEIGHT = 24;
/**
 * Skeleton width before a first result: about a chip with the placeholder
 * evaluator name, a label and a score, so the header usually doesn't shift.
 */
const FIRST_RESULT_SKELETON_WIDTH = 232;

function LastTestResultValue({
  state,
}: {
  state: Extract<RecordedRunResultState, { kind: "annotated" | "failed" }>;
}) {
  if (state.kind === "annotated") {
    return (
      <>
        <span className="record-inspector__last-result-chips">
          {state.annotations.map((annotation, index) => (
            <span key={index} className="record-inspector__last-result-chip">
              <AnnotationPreviewPopoverButton annotation={annotation} compact />
            </span>
          ))}
        </span>
        <OutputErrorsNote errors={state.errors} />
      </>
    );
  }
  return (
    <TooltipTrigger delay={300}>
      <TriggerWrap>
        <Text size="S" color="danger">
          Error
        </Text>
      </TriggerWrap>
      <Tooltip placement="bottom">
        <TooltipArrow />
        {state.message}
      </Tooltip>
    </TooltipTrigger>
  );
}

/** A section title in the inspector's details, with an optional description. */
export function EvaluatorRecordInspectorSectionTitle({
  title,
  description,
}: {
  title: string;
  description?: ReactNode;
}) {
  return (
    <Flex direction="row" alignItems="baseline" gap="size-100" wrap>
      <Heading level={3} className="record-inspector__section-title">
        {title}
      </Heading>
      {description ? (
        <Text size="XS" color="text-500">
          {description}
        </Text>
      ) : null}
    </Flex>
  );
}

const inspectorCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  .record-inspector__header {
    flex: none;
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--global-dimension-size-50) var(--global-dimension-size-200);
    // Matches the table header's height so they line up, but not its styling,
    // which would read as a second table.
    box-sizing: border-box;
    min-height: var(--global-table-header-height);
    padding: var(--global-dimension-size-50) var(--global-dimension-size-200);
    border-bottom: 1px solid var(--global-border-color-default);
    font-size: var(--global-font-size-s);
    a {
      flex: none;
      white-space: nowrap;
    }
  }
  // When the record can't keep its basis width, the actions wrap to their own
  // line. Age and latency wrap onto lines the fixed height clips, so they show
  // only when they fit. They aren't focusable, so clipping hides nothing
  // interactive; "clip" rather than "hidden" avoids a scroll container.
  .record-inspector__record {
    flex: 1 1 var(--global-dimension-size-1600);
    min-width: 0;
    container-type: inline-size;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    align-content: flex-start;
    column-gap: var(--global-dimension-size-100);
    height: var(--global-button-height-s);
    overflow: clip;
    // Room for the id badge's focus ring, which extends past its box.
    padding-inline-end: var(--global-dimension-size-100);
  }
  // Shrinks rather than wraps, so the name truncates and the id stays.
  .record-inspector__title {
    flex: 0 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--global-dimension-size-100);
    height: var(--global-button-height-s);
    > * {
      flex: none;
    }
  }
  .record-inspector__name {
    ${truncateSingleCSS}
    flex: 0 1 auto;
    min-width: 0;
    font-weight: 600;
    color: var(--global-text-color-900);
  }
  // Hide the id where it would leave the name under 64px beside the widest
  // kind token.
  @container (width < 240px) {
    .record-inspector__id {
      display: none;
    }
  }
  .record-inspector__meta {
    display: contents;
    white-space: nowrap;
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-xs);
    > * {
      flex: none;
    }
  }
  .record-inspector__body {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    // No overscroll bounce or scroll chaining to the dialog.
    overscroll-behavior: none;
    padding: var(--global-dimension-size-150) var(--global-dimension-size-200)
      var(--global-dimension-size-200);
  }
  .record-inspector__sections {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-300);
  }
  // The basis keeps a wide chip whole until it has to truncate; max-content
  // stops a narrow result, like an error, from growing and wrapping the
  // actions.
  .record-inspector__last-result {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--global-dimension-size-75);
    flex: 1 1 var(--global-dimension-size-2400);
    min-width: 0;
    max-width: max-content;
    padding-inline-start: var(--global-dimension-size-200);
    border-inline-start: 1px solid var(--global-border-color-default);
    align-self: stretch;
    // Keeps the error, error count and stale note triggers on one line.
    > [role="button"] {
      flex: none;
      white-space: nowrap;
    }
    &[data-stale="true"] .record-inspector__last-result-chip {
      opacity: 0.5;
    }
  }
  // Chips wrap rather than squeeze each other, so a chip only truncates when
  // it is alone on its line, and its value is never cut.
  .record-inspector__last-result-chips {
    flex: 0 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--global-dimension-size-75);
  }
  // The hidden previous result holds the space; the skeleton overlays it at a
  // pill's height, vertically centered.
  .record-inspector__last-result-placeholder {
    position: relative;
    display: flex;
    align-items: center;
    min-width: 0;
  }
  .record-inspector__last-result-held {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
    visibility: hidden;
  }
  .record-inspector__last-result-skeleton {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
  }
  .record-inspector__last-result-chip {
    display: flex;
    min-width: 0;
    overflow: hidden;
  }
  .record-inspector__test-label {
    display: inline-grid;
    > span {
      grid-area: 1 / 1;
      text-align: center;
    }
    > span[data-active="false"] {
      visibility: hidden;
    }
  }
  // Right-aligned when wrapped. On a narrow line the result chip truncates
  // first, then the link and Test button wrap below it.
  .record-inspector__actions {
    flex: 0 1 auto;
    min-width: 0;
    margin-inline-start: auto;
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    justify-content: flex-end;
    align-items: center;
    gap: var(--global-dimension-size-50) var(--global-dimension-size-200);
  }
  // Matches the table header's text style.
  .record-inspector__section-title {
    margin: 0;
    font-size: var(--global-font-size-s);
    line-height: var(--global-line-height-s);
    font-weight: 600;
    color: var(--global-text-color-900);
  }
`;
