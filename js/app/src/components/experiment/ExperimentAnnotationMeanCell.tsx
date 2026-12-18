import { useMemo } from "react";
import { Cell, Pie, PieChart } from "recharts";

import {
  Flex,
  Heading,
  RichTooltip,
  Text,
  TooltipTrigger,
  TriggerWrap,
  View,
} from "@phoenix/components";
import type { AnnotationConfig } from "@phoenix/components/annotation";
import { AnnotationScoreText } from "@phoenix/components/annotation";
import { useWordColor } from "@phoenix/hooks/useWordColor";
import {
  floatFormatter,
  formatPercent,
} from "@phoenix/utils/numberFormatUtils";

import {
  ExperimentAnnotationMeanDelta,
  ExperimentMetricCell,
} from "./ExperimentMetricDelta";
import { ExperimentScoreBar } from "./ExperimentScoreBar";
import {
  getScoreBarScale,
  getUnfavorableOptimizationValue,
} from "./experimentScoreUtils";

/**
 * An experiment's mean score for one annotation in the experiments table: the
 * value, red when it is unfavorable, over a bar in the annotation's color on
 * the config's scale. A ring before the value shows the share of runs that
 * have no annotation.
 */
export function ExperimentAnnotationMeanCell({
  annotationName,
  meanScore,
  minScore,
  maxScore,
  annotatedCount,
  totalRunCount,
  baselineMeanScore,
  config,
  hasDeltaSlot = false,
}: {
  annotationName: string;
  /** The experiment's mean score; null shows `--` over an empty bar */
  meanScore: number | null;
  /** The lowest mean score across experiments, the bar's floor when the config has no lower bound */
  minScore?: number | null;
  /** The highest mean score across experiments, the bar's ceiling when the config has no upper bound */
  maxScore?: number | null;
  annotatedCount: number;
  totalRunCount: number;
  /**
   * The baseline experiment's mean score; `null` when the baseline has none
   * and `undefined` when no delta is shown.
   */
  baselineMeanScore?: number | null;
  /** The annotation's config, for the bar's scale and the value's color */
  config?: AnnotationConfig;
  /** Keeps the delta slot open on rows without a delta, such as the baseline */
  hasDeltaSlot?: boolean;
}) {
  const color = useWordColor(annotationName);
  const { min, max } = getScoreBarScale({
    config,
    fallbackMin: minScore,
    fallbackMax: maxScore,
  });
  const bar = (
    <ExperimentScoreBar
      score={meanScore}
      min={min}
      max={max}
      color={color}
      label={`${annotationName} mean score`}
    />
  );
  if (meanScore == null) {
    return (
      <ExperimentMetricCell value="--" bar={bar} hasDeltaSlot={hasDeltaSlot} />
    );
  }
  const unannotatedRatio =
    totalRunCount > 0 ? 1 - annotatedCount / totalRunCount : 0;
  return (
    <ExperimentMetricCell
      leading={
        unannotatedRatio > 0.0 ? (
          <TooltipTrigger>
            <TriggerWrap>
              <MissingAnnotationPieChart unannotatedRatio={unannotatedRatio} />
            </TriggerWrap>
            <RichTooltip>
              <View width="size-2000">
                <Text size="XS">
                  {formatPercent(unannotatedRatio * 100)} (
                  {totalRunCount - annotatedCount}/{totalRunCount}) missing{" "}
                  {annotationName}
                </Text>
              </View>
            </RichTooltip>
          </TooltipTrigger>
        ) : undefined
      }
      value={
        <TooltipTrigger>
          <TriggerWrap>
            <AnnotationScoreText
              fontFamily="mono"
              optimizationValue={getUnfavorableOptimizationValue({
                config,
                score: meanScore,
              })}
              hasBackground={false}
            >
              {floatFormatter(meanScore)}
            </AnnotationScoreText>
          </TriggerWrap>
          <RichTooltip>
            <View width="size-2400">
              <Heading level={3} weight="heavy">
                {annotationName}
              </Heading>
              <Flex direction="column">
                <TooltipRow label="Mean Score" value={meanScore} />
                <TooltipRow label="All Experiments Min" value={minScore} />
                <TooltipRow label="All Experiments Max" value={maxScore} />
              </Flex>
            </View>
          </RichTooltip>
        </TooltipTrigger>
      }
      bar={bar}
      delta={
        baselineMeanScore !== undefined ? (
          <ExperimentAnnotationMeanDelta
            annotationName={annotationName}
            meanScore={meanScore}
            baseMeanScore={baselineMeanScore}
            config={config}
            size="XS"
            tooltipPlacement="top"
            variant="tabular"
          />
        ) : undefined
      }
      hasDeltaSlot={hasDeltaSlot}
    />
  );
}

function TooltipRow({
  label,
  value,
}: {
  label: string;
  value: number | null | undefined;
}) {
  return (
    <Flex justifyContent="space-between">
      <Text weight="heavy" size="XS">
        {label}
      </Text>
      <Text size="XS">{floatFormatter(value)}</Text>
    </Flex>
  );
}

function MissingAnnotationPieChart({
  unannotatedRatio,
}: {
  unannotatedRatio: number;
}) {
  const size = 16;

  const chartData = useMemo(
    () => [
      { name: "hasAnnotation", value: 1 - unannotatedRatio },
      { name: "missingAnnotation", value: unannotatedRatio },
    ],
    [unannotatedRatio]
  );

  return (
    <PieChart width={size} height={size}>
      <Pie
        data={chartData}
        dataKey="value"
        nameKey="name"
        cx="50%"
        cy="50%"
        innerRadius={6}
        outerRadius={8}
        strokeWidth={0}
        stroke="transparent"
        startAngle={90}
        endAngle={-270}
        isAnimationActive={false}
      >
        {chartData.map((entry) => (
          <Cell
            key={entry.name}
            fill={
              entry.name === "missingAnnotation"
                ? "var(--global-color-warning)"
                : "var(--global-color-gray-300)"
            }
            opacity={entry.name === "missingAnnotation" ? 0.8 : 0.5}
          />
        ))}
      </Pie>
    </PieChart>
  );
}
