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
import { prependBasename } from "@phoenix/utils/routingUtils";
import { formatElapsedShort } from "@phoenix/utils/timeFormatUtils";

/**
 * The docked detail of the focused record: what each variable resolved to,
 * and the record's data to map from. It sits in a fixed region so arrowing
 * through records reads each in the same place. The verdict is not repeated
 * here: the record's row above already carries it with its explanation, the
 * way a span carries its name and excerpt. The header keeps the record's own
 * Test button, so the record being read can be run without finding its row.
 */
export function EvaluatorRecordInspector({
  entry,
  recordNoun,
  recordToken,
  details,
  isRunnable,
  runBlocker,
  onRun,
}: {
  entry: RecordedRunEntry;
  /** What the record is, in prose: "span", "example". */
  recordNoun: string;
  /** The token before the record's name that says what kind of record it is. */
  recordToken: ReactNode;
  /** What the evaluator reads from the record, under the header. */
  details: ReactNode;
  isRunnable: boolean;
  /** Why nothing can run right now, shown on the disabled Test button. */
  runBlocker: string | null;
  onRun: () => void;
}) {
  const { row, run, resultState } = entry;
  // A re-test in flight still counts: the button keeps its label, so it does
  // not change width under the pointer while the test runs.
  const hasResult =
    run != null && (run.status !== "running" || run.previous != null);
  const testBlocker = getRowTestBlocker({
    entry,
    recordNoun,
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
            {/* A session is named by its id; repeating it says nothing. */}
            {!row.isSample && row.recordId !== row.name ? (
              <span className="record-inspector__id">
                <IDBadge
                  id={row.recordId}
                  label={shortenRecordId(row.recordId)}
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
          {/* The record's href is an app path; opened in a new tab it leaves
              the router, so the root path the app is served under is added
              here. */}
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

/**
 * The inspector's Test button, in its header beside the record it runs: the
 * one obvious way to run the record being read.
 */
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
        // A spinner in the icon's place rather than a "Testing…" label, so
        // the button keeps its width while it runs.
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
      {/* Both labels take the same cell and only one shows, so the button is
          as wide as "Re-test" from the start and does not grow when the
          first result turns it into one. */}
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
 * What the last test of this record said, beside the button that runs it,
 * so a test started from here shows its outcome here too. It mirrors the
 * row's Result cell: the verdict chip, or an error with its message on
 * hover. While a test runs the segment holds its place under a skeleton:
 * a re-test keeps the previous result laid out, hidden, so the skeleton is
 * exactly its size; a first test reserves a chip's worth of room. Before the
 * first test there is no segment.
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

/** A compact chip's height: its pill, without the button's padding. */
const CHIP_HEIGHT = 24;
/**
 * Room for a first verdict before its size is known: the chip a new
 * evaluator's stand-in name and a label and score take, so the common case
 * lands without moving the header.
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

/** A section of the inspector's details: its title, and what it holds. */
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
    // The same height as the table header above it so the two bands line up,
    // but a plain band: painted like a table header it reads as a second grid.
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
  // The record keeps at least its basis beside the actions; with less room
  // than that, the actions drop onto a line of their own. Within it, the age
  // and latency show only where they fit whole: the row wraps them onto lines
  // its one-line height clips. They are plain text, so nothing focusable is
  // ever clipped, and clip rather than hidden leaves nothing to scroll.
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
    // Room for the id's focus ring where the id ends the line: the quiet
    // badge already reaches past its own box by its hover padding.
    padding-inline-end: var(--global-dimension-size-100);
  }
  // Always first on the record's line, so it shrinks to fit rather than wrap:
  // the name truncates and the id stays.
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
  // Where the id would leave the name under 64px beside the widest kind
  // token, the id goes too.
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
    // No bounce at the ends, and no scroll chaining out to the dialog.
    overscroll-behavior: none;
    padding: var(--global-dimension-size-150) var(--global-dimension-size-200)
      var(--global-dimension-size-200);
  }
  .record-inspector__sections {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-300);
  }
  // A segment of its own, set off from the record's name by a rule. Its basis
  // keeps a wide chip whole beside the link and button until it truncates;
  // a narrower result, such as an error, is never laid out wider than itself,
  // so it does not push them onto a line of their own.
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
    // The error, error count, and stale note, each behind its tooltip
    // trigger, keep their words on one line.
    > [role="button"] {
      flex: none;
      white-space: nowrap;
    }
    &[data-stale="true"] .record-inspector__last-result-chip {
      opacity: 0.5;
    }
  }
  // Several outputs wrap onto lines of their own, as the Result column stacks
  // them, rather than squeeze each other: a chip truncates its name only when
  // it is alone on its line, so its value is never cut.
  .record-inspector__last-result-chips {
    flex: 0 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--global-dimension-size-75);
  }
  // The previous result keeps its room but not its looks; the skeleton
  // over it is the chip's pill: its width, a pill's height, and centred on
  // the header's middle line like everything else in it.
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
  // On a line of their own the actions stay at the end. Where even that line
  // is short, the result chip truncates its evaluator's name, and below its
  // basis the link and Test button wrap under it rather than clip its value.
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
  // The same register as the table header above: one heading style for the
  // dense half of the dialog rather than a third one.
  .record-inspector__section-title {
    margin: 0;
    font-size: var(--global-font-size-s);
    line-height: var(--global-line-height-s);
    font-weight: 600;
    color: var(--global-text-color-900);
  }
`;
