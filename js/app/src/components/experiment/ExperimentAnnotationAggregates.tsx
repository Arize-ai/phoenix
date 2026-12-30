import { css } from "@emotion/react";

import { Text } from "@phoenix/components";
import {
  type AnnotationConfig,
  AnnotationScoreText,
} from "@phoenix/components/annotation";
import { Skeleton } from "@phoenix/components/core/loading";
import type { ExecutionState } from "@phoenix/components/core/types";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { useWordColor } from "@phoenix/hooks";
import { assertUnreachable } from "@phoenix/typeUtils";
import { floatFormatter } from "@phoenix/utils/numberFormatUtils";

import { indexSummariesByAnnotationName } from "./experimentDeltaUtils";
import { ExperimentAnnotationMeanDelta } from "./ExperimentMetricDelta";
import { ExperimentScoreBar } from "./ExperimentScoreBar";
import {
  type AnnotationScoreRange,
  getScoreBarScale,
  getUnfavorableOptimizationValue,
} from "./experimentScoreUtils";

/**
 * The shape of annotation summary data needed to render aggregates.
 */
export type AnnotationSummary = {
  annotationName: string;
  meanScore: number | null;
};

type ExperimentAnnotationAggregatesProps = {
  /**
   * The current execution state
   * - idle: No experiment has been run yet (shows placeholder with --)
   * - running: Experiment is in progress (shows skeleton loaders)
   * - complete: Experiment finished (shows actual data)
   */
  executionState: ExecutionState;
  /**
   * Configs for all expected annotations/evaluators.
   * Used to show names and maintain consistent ordering.
   */
  annotationConfigs: readonly AnnotationConfig[];
  /**
   * Annotation summaries with mean scores (required when executionState is "complete")
   */
  annotationSummaries?: readonly AnnotationSummary[];
  /**
   * Whether this is a placeholder in a non-experiment column (e.g., reference output).
   * When true, renders with reduced opacity.
   */
  isPlaceholder?: boolean;
  /**
   * The base experiment's annotation summaries to show deltas against.
   * Omitted on the base column and when deltas are hidden.
   */
  baseAnnotationSummaries?: readonly AnnotationSummary[];
  /**
   * Each annotation's score range across the dataset's experiments, keyed by
   * annotation name. A bar spans it at each end the config does not bound;
   * without it, a config with no bounds spans 0 to 1 and one with a single
   * bound draws no bar.
   */
  annotationScoreRangesByName?: Readonly<Record<string, AnnotationScoreRange>>;
};

// One grid for the whole list, so values and deltas line up across rows
const listCSS = css`
  display: grid;
  grid-template-columns: minmax(100px, 1fr) max-content max-content;
  column-gap: var(--global-dimension-size-100);
`;

const listItemCSS = css`
  display: grid;
  grid-template-columns: subgrid;
  grid-column: 1 / -1;
  /* A fixed line height keeps rows aligned across columns with and without deltas */
  grid-template-rows: var(--global-dimension-size-300) auto;
  align-items: center;
  row-gap: var(--global-dimension-size-25);
  padding-block: var(--global-dimension-size-25);

  .experiment-annotation-aggregate__value {
    display: inline-flex;
    align-items: center;
    justify-content: flex-end;
    gap: var(--global-dimension-size-100);
  }
  .experiment-annotation-aggregate__delta {
    display: inline-flex;
    align-items: center;
    justify-self: end;
  }
  .experiment-annotation-aggregate__bar {
    grid-column: 1 / -1;
  }
`;

const placeholderCSS = css`
  opacity: 0.5;
`;

/**
 * Component that displays aggregate annotation scores (averages) in column headers.
 * Handles idle, running (loading), and complete states to prevent layout shifts.
 */
export function ExperimentAnnotationAggregates({
  executionState,
  annotationConfigs,
  annotationSummaries,
  isPlaceholder = false,
  baseAnnotationSummaries,
  annotationScoreRangesByName,
}: ExperimentAnnotationAggregatesProps) {
  const summaryByName = indexSummariesByAnnotationName(annotationSummaries);
  const baseSummaryByName =
    baseAnnotationSummaries != null
      ? indexSummariesByAnnotationName(baseAnnotationSummaries)
      : null;

  // Don't render if there are no annotation configs
  if (annotationConfigs.length === 0) {
    return null;
  }

  return (
    <ul css={[listCSS, isPlaceholder && placeholderCSS]}>
      {annotationConfigs.map((config) => {
        const summary = summaryByName[config.name];
        const meanScore = summary?.meanScore;

        return (
          <ExperimentAnnotationAggregateItem
            key={config.name}
            config={config}
            meanScore={meanScore}
            executionState={executionState}
            scoreRange={annotationScoreRangesByName?.[config.name]}
            baseMeanScore={
              baseSummaryByName
                ? (baseSummaryByName[config.name]?.meanScore ?? null)
                : undefined
            }
          />
        );
      })}
    </ul>
  );
}

/**
 * One annotation's average: the name, the value and its delta on one line,
 * over a bar in the annotation's color that spans the row.
 */
function ExperimentAnnotationAggregateItem({
  config,
  meanScore,
  executionState,
  scoreRange,
  baseMeanScore,
}: {
  config: AnnotationConfig;
  meanScore: number | null | undefined;
  executionState: ExecutionState;
  scoreRange: AnnotationScoreRange | undefined;
  /**
   * The base experiment's mean score; `null` when the base has none and
   * `undefined` when no delta is shown.
   */
  baseMeanScore?: number | null;
}) {
  const annotationColor = useWordColor(config.name);
  const scale = getScoreBarScale({
    config,
    fallbackMin: scoreRange?.minScore,
    fallbackMax: scoreRange?.maxScore,
  });
  const barLabel = `${config.name} average score`;

  return (
    <li css={listItemCSS}>
      <Text color="inherit" minWidth={0} weight="heavy">
        <Truncate maxWidth="100%">{config.name}</Truncate>
      </Text>
      <span className="experiment-annotation-aggregate__value">
        <Text size="S" fontFamily="mono" color="gray-500">
          AVG
        </Text>
        <AggregateValue
          executionState={executionState}
          meanScore={meanScore}
          config={config}
        />
      </span>
      <span className="experiment-annotation-aggregate__delta">
        {executionState === "complete" &&
          baseMeanScore !== undefined &&
          meanScore != null && (
            <ExperimentAnnotationMeanDelta
              annotationName={config.name}
              meanScore={meanScore}
              baseMeanScore={baseMeanScore}
              config={config}
              tooltipPlacement="top"
            />
          )}
      </span>
      <span className="experiment-annotation-aggregate__bar">
        {executionState === "running" ? (
          <Skeleton width="100%" height="var(--global-dimension-size-40)" />
        ) : (
          <ExperimentScoreBar
            score={executionState === "complete" ? meanScore : null}
            scale={scale}
            color={annotationColor}
            label={barLabel}
          />
        )}
      </span>
    </li>
  );
}

function AggregateValue({
  executionState,
  meanScore,
  config,
}: {
  executionState: ExecutionState;
  meanScore: number | null | undefined;
  config: AnnotationConfig;
}) {
  const missingValue = (
    <Text size="S" fontFamily="mono" color="text-300">
      --
    </Text>
  );
  switch (executionState) {
    case "running":
      return <Skeleton width={40} height="1em" />;
    case "idle":
      return missingValue;
    case "complete":
      if (meanScore == null) {
        return missingValue;
      }
      return (
        <AnnotationScoreText
          size="S"
          fontFamily="mono"
          optimizationValue={getUnfavorableOptimizationValue({
            config,
            score: meanScore,
          })}
          hasBackground={false}
        >
          {floatFormatter(meanScore)}
        </AnnotationScoreText>
      );
    default:
      return assertUnreachable(executionState);
  }
}
