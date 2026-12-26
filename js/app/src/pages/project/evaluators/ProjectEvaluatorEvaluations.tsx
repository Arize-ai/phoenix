import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { graphql, useLazyLoadQuery, usePaginationFragment } from "react-relay";
import { useNavigate, useParams, useSearchParams } from "react-router";

import { Flex, Icon, Icons, LinkButton, Text } from "@phoenix/components";
import { AnnotationScoreText } from "@phoenix/components/annotation/AnnotationScoreText";
import { AnnotationTooltip } from "@phoenix/components/annotation/AnnotationTooltip";
import {
  type AnnotationOptimizationConfig,
  getOptimizationValueFromConfig,
} from "@phoenix/components/annotation/optimizationUtils";
import { EmptyState, EmptyStateGraphic } from "@phoenix/components/core/empty";
import { LoadMoreRow } from "@phoenix/components/table/LoadMoreRow";
import {
  getCommonPinningStyles,
  selectableTableCSS,
} from "@phoenix/components/table/styles";
import { TableEmptyWrap } from "@phoenix/components/table/TableEmptyWrap";
import {
  appTableFeatures,
  type ColumnDef,
} from "@phoenix/components/table/tableFeatures";
import { TimestampCell } from "@phoenix/components/table/TimestampCell";
import { SELECTED_SPAN_NODE_ID_PARAM } from "@phoenix/constants/searchParams";
import {
  type ProjectEvaluatorResultAnnotation,
  useProjectEvaluatorResultAnnotations,
} from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import type { ProjectEvaluatorEvaluationsQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEvaluationsQuery.graphql";
import type {
  ProjectEvaluatorEvaluationsTable_projectEvaluator$data,
  ProjectEvaluatorEvaluationsTable_projectEvaluator$key,
} from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorEvaluationsTable_projectEvaluator.graphql";
import {
  formatEvaluationTargetPlural,
  formatResultLabel,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import {
  type ProjectEvaluatorEvaluationTargetLink,
  useProjectEvaluatorPaths,
} from "@phoenix/pages/project/evaluators/projectEvaluatorPaths";
import { getProjectEvaluatorTargetIconSvg } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTargetIcon";
import type { ProjectEvaluatorTarget } from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { assertUnreachable } from "@phoenix/typeUtils";
import { getEvaluatorOutputName } from "@phoenix/utils/evaluatorAnnotationNames";

const DEFAULT_PAGE_SIZE = 50;

const tableContainerCSS = css`
  flex: 1 1 auto;
  overflow: auto;
  height: 100%;
`;

/**
 * The tooltip opens beside its trigger, and the trigger is a block that fills
 * the cell, so the cell shrinks it to the value's width.
 */
const resultValueCSS = css`
  display: inline-flex;
`;

const explanationCSS = css`
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
`;

type EvaluationLabelFilter = { annotationName: string; label: string };

type EvaluationNode =
  ProjectEvaluatorEvaluationsTable_projectEvaluator$data["evaluations"]["edges"][number]["node"];

type EvaluationResult = EvaluationNode["results"][number];

export type EvaluationRow = {
  id: string;
  startTime: string;
  target: EvaluationNode["target"];
  targetLink: ProjectEvaluatorEvaluationTargetLink | null;
  resultsByName: ReadonlyMap<string, EvaluationResult>;
  evaluatorTraceId: string | null;
};

/**
 * A project evaluator's evaluations in a time range, newest first, each with
 * the results it wrote and links to the evaluated target and the evaluator's
 * own trace.
 */
export function ProjectEvaluatorEvaluations({
  projectEvaluatorId,
  timeRange,
  filter,
}: {
  projectEvaluatorId: string;
  timeRange: TimeRange;
  /** Keeps the evaluations with this label under this result; null for all. */
  filter: EvaluationLabelFilter | null;
}) {
  const data = useLazyLoadQuery<ProjectEvaluatorEvaluationsQuery>(
    graphql`
      query ProjectEvaluatorEvaluationsQuery(
        $id: ID!
        $timeRange: TimeRange!
        $filter: ProjectEvaluatorEvaluationFilter
      ) {
        projectEvaluator: node(id: $id) {
          ... on ProjectEvaluator {
            ...ProjectEvaluatorEvaluationsTable_projectEvaluator
              @arguments(timeRange: $timeRange, filter: $filter)
          }
        }
      }
    `,
    {
      id: projectEvaluatorId,
      timeRange: {
        start: timeRange.start.toISOString(),
        end: timeRange.end.toISOString(),
      },
      filter,
    },
    { fetchPolicy: "store-and-network" }
  );
  return (
    <ProjectEvaluatorEvaluationsTable
      projectEvaluator={data.projectEvaluator}
      filterLabel={filter?.label ?? null}
    />
  );
}

function ProjectEvaluatorEvaluationsTable({
  projectEvaluator,
  filterLabel,
  pageSize = DEFAULT_PAGE_SIZE,
}: {
  projectEvaluator: ProjectEvaluatorEvaluationsTable_projectEvaluator$key;
  filterLabel: string | null;
  pageSize?: number;
}) {
  const navigate = useNavigate();
  const paths = useProjectEvaluatorPaths();
  const { targetId: selectedTargetId, traceId: selectedEvaluatorTraceId } =
    useParams();
  const [searchParams] = useSearchParams();
  const selectedSpanNodeId = searchParams.get(SELECTED_SPAN_NODE_ID_PARAM);
  const { data, loadNext, hasNext, isLoadingNext } = usePaginationFragment(
    graphql`
      fragment ProjectEvaluatorEvaluationsTable_projectEvaluator on ProjectEvaluator
      @refetchable(queryName: "ProjectEvaluatorEvaluationsTablePaginationQuery")
      @argumentDefinitions(
        timeRange: { type: "TimeRange!" }
        filter: { type: "ProjectEvaluatorEvaluationFilter", defaultValue: null }
        after: { type: "String", defaultValue: null }
        first: { type: "Int", defaultValue: 50 }
      ) {
        id
        name
        evaluationTarget
        ...useProjectEvaluatorResultAnnotationsFragment
        evaluations(
          timeRange: $timeRange
          filter: $filter
          first: $first
          after: $after
        ) @connection(key: "ProjectEvaluatorEvaluationsTable_evaluations") {
          edges {
            node {
              id
              startTime
              target {
                __typename
                ... on Span {
                  id
                  name
                  trace {
                    traceId
                  }
                }
                ... on Trace {
                  id
                  traceId
                  rootSpan {
                    name
                  }
                }
                ... on ProjectSession {
                  id
                  sessionId
                }
              }
              results {
                name
                label
                score
                explanation
                annotatorKind
                updatedAt
                decision {
                  ...decisionAnnotation_decision @relay(mask: false)
                }
              }
              evaluatorTrace {
                traceId
              }
            }
          }
        }
      }
    `,
    projectEvaluator
  );
  const resultAnnotations = useProjectEvaluatorResultAnnotations(data);
  const rows: EvaluationRow[] = data.evaluations.edges.map(({ node }) => ({
    id: node.id,
    startTime: node.startTime,
    target: node.target,
    targetLink: getTargetLink(node.target),
    resultsByName: new Map(node.results.map((result) => [result.name, result])),
    evaluatorTraceId: node.evaluatorTrace?.traceId ?? null,
  }));
  const primaryResultName = resultAnnotations[0]?.name;
  const columns = getColumns({
    evaluatorName: data.name,
    evaluationTarget: data.evaluationTarget,
    resultAnnotations,
    hasExplanations: rows.some((row) =>
      Boolean(
        primaryResultName != null &&
        row.resultsByName.get(primaryResultName)?.explanation
      )
    ),
    targetPath: (target) =>
      paths.evaluationTarget({ projectEvaluatorId: data.id, target }),
    evaluatorTracePath: (traceId) =>
      paths.evaluatorTrace({ projectEvaluatorId: data.id, traceId }),
  });
  const table = useTable({
    features: appTableFeatures,
    columns,
    data: rows,
    state: { columnPinning: { start: [], end: ["actions"] } },
    getRowId: (row) => row.id,
  });
  const tableRows = table.getRowModel().rows;
  return (
    <div css={tableContainerCSS}>
      <table
        css={selectableTableCSS}
        style={{ width: table.getTotalSize(), minWidth: "100%" }}
      >
        <thead>
          {table.getHeaderGroups().map((headerGroup) => (
            <tr key={headerGroup.id}>
              {headerGroup.headers.map((header) => (
                <th
                  key={header.id}
                  colSpan={header.colSpan}
                  style={{
                    width: header.column.getSize(),
                    ...(header.column.getIsPinned()
                      ? { ...getCommonPinningStyles(header.column), zIndex: 3 }
                      : {}),
                  }}
                >
                  {header.isPlaceholder
                    ? null
                    : flexRender(
                        header.column.columnDef.header,
                        header.getContext()
                      )}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        {tableRows.length === 0 ? (
          <TableEmptyWrap>
            <EmptyState
              graphic={<EmptyStateGraphic variant="evaluator" />}
              title={
                filterLabel == null
                  ? "No evaluations to show"
                  : "No matching evaluations"
              }
              description={
                filterLabel == null
                  ? `None of the ${formatEvaluationTargetPlural(data.evaluationTarget)} in the selected time range has a result from this evaluator.`
                  : `None of the ${formatEvaluationTargetPlural(data.evaluationTarget)} in the selected time range is labeled ${formatResultLabel(filterLabel)}.`
              }
            />
          </TableEmptyWrap>
        ) : (
          <tbody>
            {tableRows.map((row) => {
              const { targetLink, evaluatorTraceId } = row.original;
              const isSelected =
                (targetLink != null &&
                  isTargetLinkSelected({
                    targetLink,
                    selectedTargetId,
                    selectedSpanNodeId,
                  })) ||
                (evaluatorTraceId != null &&
                  evaluatorTraceId === selectedEvaluatorTraceId);
              return (
                <tr
                  key={row.id}
                  data-selected={isSelected}
                  onClick={() => {
                    if (targetLink != null) {
                      navigate(
                        paths.evaluationTarget({
                          projectEvaluatorId: data.id,
                          target: targetLink,
                        })
                      );
                    }
                  }}
                >
                  {row.getVisibleCells().map((cell) => (
                    <td
                      key={cell.id}
                      style={
                        cell.column.getIsPinned()
                          ? getCommonPinningStyles(cell.column)
                          : undefined
                      }
                      onClick={(event) => {
                        if (cell.column.id === "actions") {
                          event.stopPropagation();
                        }
                      }}
                    >
                      {flexRender(
                        cell.column.columnDef.cell,
                        cell.getContext()
                      )}
                    </td>
                  ))}
                </tr>
              );
            })}
            {hasNext ? (
              <LoadMoreRow
                onLoadMore={() => loadNext(pageSize)}
                isLoadingNext={isLoadingNext}
              />
            ) : null}
          </tbody>
        )}
      </table>
    </div>
  );
}

export function getColumns({
  evaluatorName,
  evaluationTarget,
  resultAnnotations,
  hasExplanations,
  targetPath,
  evaluatorTracePath,
}: {
  evaluatorName: string;
  evaluationTarget: ProjectEvaluatorTarget;
  resultAnnotations: ReadonlyArray<ProjectEvaluatorResultAnnotation>;
  /**
   * Whether any loaded row's primary result has an explanation. Without one,
   * the explanation column would hold only placeholders, as it does for
   * decision and score-only evaluators.
   */
  hasExplanations: boolean;
  targetPath: (target: ProjectEvaluatorEvaluationTargetLink) => string;
  evaluatorTracePath: (traceId: string) => string;
}): ColumnDef<EvaluationRow>[] {
  const [primaryResult, ...otherResults] = resultAnnotations;
  const resultColumn = (
    resultAnnotation: ProjectEvaluatorResultAnnotation
  ): ColumnDef<EvaluationRow> => ({
    id: `result:${resultAnnotation.name}`,
    header: getEvaluatorOutputName({
      evaluatorName,
      annotationName: resultAnnotation.name,
    }),
    size: 160,
    cell: ({ row }) => (
      <EvaluationResultValue
        result={row.original.resultsByName.get(resultAnnotation.name)}
        config={resultAnnotation.config}
      />
    ),
  });
  return [
    ...(primaryResult ? [resultColumn(primaryResult)] : []),
    ...(primaryResult && hasExplanations
      ? [
          {
            id: "explanation",
            header: "explanation",
            size: 420,
            cell: ({ row }) => {
              const explanation = row.original.resultsByName.get(
                primaryResult.name
              )?.explanation;
              return explanation ? (
                <span css={explanationCSS} title={explanation}>
                  {explanation}
                </span>
              ) : (
                <Text color="text-500">--</Text>
              );
            },
          } satisfies ColumnDef<EvaluationRow>,
        ]
      : []),
    ...otherResults.map(resultColumn),
    {
      id: "target",
      header: evaluationTarget.toLowerCase(),
      size: 240,
      cell: ({ row }) => (
        <Flex direction="row" gap="size-100" alignItems="center">
          <Icon svg={getProjectEvaluatorTargetIconSvg(evaluationTarget)} />
          <Text>{getTargetName(row.original.target)}</Text>
        </Flex>
      ),
    },
    {
      id: "startTime",
      header: evaluationTarget === "SESSION" ? "session start" : "trace start",
      accessorKey: "startTime",
      size: 180,
      cell: TimestampCell,
    },
    {
      id: "actions",
      header: "",
      size: 200,
      cell: ({ row }) => {
        const { targetLink, evaluatorTraceId } = row.original;
        return (
          <Flex direction="row" gap="size-100" justifyContent="end">
            {targetLink != null ? (
              <TargetLinkButton
                targetLink={targetLink}
                to={targetPath(targetLink)}
              />
            ) : null}
            {evaluatorTraceId != null ? (
              <LinkButton
                size="S"
                leadingVisual={<Icon svg={<Icons.Trace />} />}
                to={evaluatorTracePath(evaluatorTraceId)}
              >
                Eval
              </LinkButton>
            ) : null}
          </Flex>
        );
      },
    },
  ];
}

/** Opens the evaluated trace, with the evaluated span selected for span
 * evaluators, or the evaluated session. */
function TargetLinkButton({
  targetLink,
  to,
}: {
  targetLink: ProjectEvaluatorEvaluationTargetLink;
  to: string;
}) {
  switch (targetLink.kind) {
    case "trace":
      return (
        <LinkButton
          size="S"
          leadingVisual={<Icon svg={<Icons.Trace />} />}
          to={to}
        >
          Trace
        </LinkButton>
      );
    case "session":
      return (
        <LinkButton
          size="S"
          leadingVisual={
            <Icon svg={getProjectEvaluatorTargetIconSvg("SESSION")} />
          }
          to={to}
        >
          Session
        </LinkButton>
      );
    default:
      return assertUnreachable(targetLink);
  }
}

/** An evaluation result's label, or its score when it has no label, colored by
 * whether it is good or bad under the output's optimization direction. */
function EvaluationResultValue({
  result,
  config,
}: {
  result: EvaluationResult | undefined;
  config: AnnotationOptimizationConfig | undefined;
}) {
  if (result == null) {
    return <Text color="text-500">--</Text>;
  }
  const value = result.label ?? result.score ?? "--";
  return (
    <div css={resultValueCSS}>
      <AnnotationTooltip annotation={result} placement="end">
        <AnnotationScoreText
          size="S"
          optimizationValue={getOptimizationValueFromConfig({
            config,
            score: result.score,
          })}
        >
          {value}
        </AnnotationScoreText>
      </AnnotationTooltip>
    </div>
  );
}

function getTargetLink(
  target: EvaluationNode["target"]
): ProjectEvaluatorEvaluationTargetLink | null {
  switch (target.__typename) {
    case "Span":
      return {
        kind: "trace",
        traceId: target.trace.traceId,
        spanNodeId: target.id,
      };
    case "Trace":
      return { kind: "trace", traceId: target.traceId };
    case "ProjectSession":
      return { kind: "session", sessionId: target.id };
    case "%other":
      return null;
    default:
      return assertUnreachable(target);
  }
}

function isTargetLinkSelected({
  targetLink,
  selectedTargetId,
  selectedSpanNodeId,
}: {
  targetLink: ProjectEvaluatorEvaluationTargetLink;
  selectedTargetId: string | undefined;
  selectedSpanNodeId: string | null;
}): boolean {
  if (targetLink.kind === "session") {
    return targetLink.sessionId === selectedTargetId;
  }
  return (
    targetLink.traceId === selectedTargetId &&
    (targetLink.spanNodeId == null ||
      targetLink.spanNodeId === selectedSpanNodeId)
  );
}

function getTargetName(target: EvaluationNode["target"]): string {
  switch (target.__typename) {
    case "Span":
      return target.name;
    case "Trace":
      return target.rootSpan?.name ?? target.traceId;
    case "ProjectSession":
      return target.sessionId;
    case "%other":
      return "--";
    default:
      return assertUnreachable(target);
  }
}
