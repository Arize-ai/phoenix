import { css } from "@emotion/react";
import { Suspense } from "react";
import { graphql, useFragment } from "react-relay";

import {
  Alert,
  Button,
  Flex,
  ListBox,
  Popover,
  Select,
  SelectChevronUpDownIcon,
  SelectItem,
  SelectValue,
  Token,
  View,
} from "@phoenix/components";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { useTimeRangeSelectionKey } from "@phoenix/components/datetime";
import { ErrorBoundary } from "@phoenix/components/exception";
import { TableSkeleton } from "@phoenix/components/table";
import {
  type ProjectEvaluatorResultAnnotation,
  useProjectEvaluatorResultAnnotations,
} from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import type { ProjectEvaluatorEvaluationsView_projectEvaluator$key } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEvaluationsView_projectEvaluator.graphql";
import { listAvailableEvaluationCharts } from "@phoenix/pages/project/evaluators/projectEvaluatorEvaluationChartCatalog";
import {
  ProjectEvaluatorEvaluationChartsPanelGroup,
  ProjectEvaluatorEvaluationChartsSelector,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluationCharts";
import { ProjectEvaluatorEvaluations } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluations";
import { formatResultLabel } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { useEvaluationResultSelection } from "@phoenix/pages/project/evaluators/useEvaluationResultSelection";
import { getEvaluatorOutputName } from "@phoenix/utils/evaluatorAnnotationNames";

const contentCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const tableCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  transition: opacity 150ms ease-in-out;
  &[aria-busy="true"] {
    opacity: 0.6;
  }
`;

/**
 * A project evaluator's evaluations under charts of them. Choosing a label
 * filters the table to it and shows its share alone in the results chart.
 */
export function ProjectEvaluatorEvaluationsView({
  projectEvaluator,
  timeRange,
  onTimeRangeSelected,
}: {
  projectEvaluator: ProjectEvaluatorEvaluationsView_projectEvaluator$key;
  timeRange: TimeRange;
  /** Called when a brush selection on a chart narrows the range. */
  onTimeRangeSelected: (timeRange: TimeRange) => void;
}) {
  const data = useFragment(
    graphql`
      fragment ProjectEvaluatorEvaluationsView_projectEvaluator on ProjectEvaluator {
        id
        name
        evaluationTarget
        tracingEnabled
        project {
          id
        }
        traceProject {
          id
        }
        evaluator {
          kind
          ... on DecisionEvaluator {
            scoringConfig {
              questions {
                ... on DecisionScaleScoring {
                  includeLabel
                }
              }
            }
          }
        }
        ...useProjectEvaluatorResultAnnotationsFragment
      }
    `,
    projectEvaluator
  );
  const resultAnnotations = useProjectEvaluatorResultAnnotations(data);
  const selection = useEvaluationResultSelection(resultAnnotations);
  const { resultAnnotation, label, optimisticLabel, isPending, selectLabel } =
    selection;
  const timeRangeSelectionKey = useTimeRangeSelectionKey();
  const { kind, scoringConfig } = data.evaluator;
  // A decision's outputs and scoring settings both follow its questions' order.
  const decisionScoring =
    scoringConfig?.questions[resultAnnotations.indexOf(resultAnnotation)];
  const availableCharts = listAvailableEvaluationCharts({
    // A decision's yes/no answers are configured as scores but carry labels.
    hasLabels:
      decisionScoring == null
        ? resultAnnotation.config?.annotationType !== "CONTINUOUS"
        : decisionScoring.includeLabel !== false,
    hasCost: kind === "DECISION" || kind === "LLM",
  });
  const filter =
    label == null ? null : { annotationName: resultAnnotation.name, label };
  const filterKey = JSON.stringify(filter);
  const outputName =
    resultAnnotations.length > 1
      ? getEvaluatorOutputName({
          evaluatorName: data.name,
          annotationName: resultAnnotation.name,
        })
      : null;
  const labelFilterText =
    optimisticLabel == null
      ? null
      : `${outputName ?? "label"}: ${formatResultLabel(optimisticLabel)}`;
  return (
    <ProjectEvaluatorEvaluationChartsPanelGroup
      availableCharts={availableCharts}
      projectEvaluatorId={data.id}
      evaluatedProjectId={data.project.id}
      traceProjectId={data.traceProject.id}
      evaluationTarget={data.evaluationTarget}
      isTracingEnabled={data.tracingEnabled}
      selection={selection}
      outputName={outputName}
      timeRange={timeRange}
      onTimeRangeSelected={onTimeRangeSelected}
    >
      <div css={contentCSS}>
        <View
          padding="size-100"
          borderBottomWidth="thin"
          borderBottomColor="default"
          flex="none"
        >
          <Flex
            direction="row"
            gap="size-100"
            alignItems="center"
            justifyContent="space-between"
          >
            <Flex direction="row" alignItems="center" minWidth={0}>
              {labelFilterText != null ? (
                <Token
                  maxWidth="var(--global-dimension-size-3600)"
                  title={labelFilterText}
                  onRemove={() => selectLabel(null)}
                >
                  {labelFilterText}
                </Token>
              ) : null}
            </Flex>
            <Flex
              direction="row"
              gap="size-100"
              alignItems="center"
              flex="none"
            >
              {resultAnnotations.length > 1 ? (
                <OutputSelect
                  evaluatorName={data.name}
                  resultAnnotations={resultAnnotations}
                  selectedAnnotationName={resultAnnotation.name}
                  onChange={selection.selectOutput}
                />
              ) : null}
              <ProjectEvaluatorEvaluationChartsSelector
                availableCharts={availableCharts}
              />
            </Flex>
          </Flex>
        </View>
        <div css={tableCSS} aria-busy={isPending}>
          <ErrorBoundary
            resetKey={`${timeRangeSelectionKey} ${filterKey}`}
            fallback={() => (
              <View padding="size-200">
                <Alert variant="danger">Couldn't load the evaluations</Alert>
              </View>
            )}
          >
            <Suspense
              key={timeRangeSelectionKey}
              fallback={<TableSkeleton rowCount="fill" />}
            >
              <ProjectEvaluatorEvaluations
                // Starts a newly filtered table from its first row.
                key={filterKey}
                projectEvaluatorId={data.id}
                timeRange={timeRange}
                filter={filter}
              />
            </Suspense>
          </ErrorBoundary>
        </div>
      </div>
    </ProjectEvaluatorEvaluationChartsPanelGroup>
  );
}

/** Picks which of the evaluator's outputs the results and labels charts show. */
function OutputSelect({
  evaluatorName,
  resultAnnotations,
  selectedAnnotationName,
  onChange,
}: {
  evaluatorName: string;
  resultAnnotations: ReadonlyArray<ProjectEvaluatorResultAnnotation>;
  selectedAnnotationName: string;
  onChange: (annotationName: string) => void;
}) {
  return (
    <Select
      aria-label="Output"
      value={selectedAnnotationName}
      onChange={(key) => {
        if (key != null) {
          onChange(String(key));
        }
      }}
    >
      <Button>
        <SelectValue>
          {({ selectedText }) => (
            <Truncate maxWidth="var(--global-dimension-size-2400)">
              {selectedText}
            </Truncate>
          )}
        </SelectValue>
        <SelectChevronUpDownIcon />
      </Button>
      <Popover placement="bottom end">
        <ListBox>
          {resultAnnotations.map(({ name }) => {
            const outputName = getEvaluatorOutputName({
              evaluatorName,
              annotationName: name,
            });
            return (
              <SelectItem key={name} id={name} textValue={outputName}>
                {outputName}
              </SelectItem>
            );
          })}
        </ListBox>
      </Popover>
    </Select>
  );
}
