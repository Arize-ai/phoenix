import { css } from "@emotion/react";
import type { RowData } from "@tanstack/react-table";
import { flexRender, useTable } from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { throttle } from "lodash";
import {
  type SetStateAction,
  memo,
  type ReactNode,
  type RefObject,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  graphql,
  useLazyLoadQuery,
  usePaginationFragment,
  useRefetchableFragment,
  useRelayEnvironment,
} from "react-relay";
import { useSearchParams } from "react-router";
import { requestSubscription } from "relay-runtime";
import { useStore } from "zustand";

import {
  createSetExpectedOutputClientAction,
  type ExpectedOutputExampleRow,
} from "@phoenix/agent/tools/playgroundEvaluator";
import { getInstanceLabel } from "@phoenix/agent/tools/playgroundPrompt";
import { registerUIOperations } from "@phoenix/agent/uiOperations/catalog";
import { setExpectedOutputOperation } from "@phoenix/agent/uiOperations/operations/playgroundEvaluator";
import {
  Alert,
  ExpandableContent,
  Flex,
  Icon,
  IconButton,
  Icons,
  ParagraphSkeleton,
  ProgressCircle,
  Text,
  View,
  ViewportModal,
  ViewportModalOverlay,
  VisuallyHidden,
} from "@phoenix/components";
import type { AnnotationConfig } from "@phoenix/components/annotation";
import {
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
} from "@phoenix/components/core/tooltip";
import { DynamicContent } from "@phoenix/components/DynamicContent";
import {
  type AnnotationError,
  type AnnotationWithTrace,
  calculateAnnotationListHeight,
  calculateEstimatedRowHeight,
  CELL_PRIMARY_CONTENT_HEIGHT,
  ExperimentAnnotationAggregates,
  ExperimentCostAndLatencySummary,
  ExperimentInputCell,
  ExperimentMetadataCell,
  ExperimentReferenceOutputCell,
  ExperimentRunCellAnnotationsList,
} from "@phoenix/components/experiment";
import { CellTop, EditableJSONCell } from "@phoenix/components/table";
import {
  borderedTableCSS,
  editableTableCSS,
  tableCSS,
} from "@phoenix/components/table/styles";
import { TableEmpty } from "@phoenix/components/table/TableEmpty";
import type { ColumnDef, Table } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { SpanTokenCosts } from "@phoenix/components/trace";
import { LatencyText } from "@phoenix/components/trace/LatencyText";
import { SpanTokenCount } from "@phoenix/components/trace/SpanTokenCount";
import { SELECTED_SPAN_NODE_ID_PARAM } from "@phoenix/constants/searchParams";
import { useAgentStore } from "@phoenix/contexts/AgentContext";
import { useCredentialsContext } from "@phoenix/contexts/CredentialsContext";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { usePreferencesContext } from "@phoenix/contexts/PreferencesContext";
import { useStableSearchParams } from "@phoenix/hooks";
import {
  getPlaygroundEvaluatorTask,
  getPlaygroundMode,
  getTemplateVariablesPath,
  isDecisionInstance,
} from "@phoenix/store/playground";
import {
  arePlaygroundInstancesEqualExceptProgress,
  selectPlaygroundInstance,
  selectPlaygroundInstanceDecisionPrompt,
} from "@phoenix/store/playground/selectors";
import type {
  EditableTableDiff,
  EditableTableStore,
} from "@phoenix/types/table";
import { assertUnreachable, isStringKeyedObject } from "@phoenix/typeUtils";
import { getErrorMessagesFromRelaySubscriptionError } from "@phoenix/utils/errorUtils";
import {
  extractPathsFromDatasetExamples,
  getValueAtPath,
} from "@phoenix/utils/objectUtils";

import {
  applyExperimentCompareSlideoverState,
  getCompareRowProps,
  parseExperimentCompareSlideoverState,
  useExperimentCompareSlideoverState,
} from "../experiment/compareSlideover";
import { ExperimentRepetitionSelector } from "../experiment/ExperimentRepetitionSelector";
import type { SelectedTraceDetails } from "../experiment/TraceDetailsDrawer";
import type { PlaygroundDatasetExamplesTableExpectedOutputsFragment$key } from "./__generated__/PlaygroundDatasetExamplesTableExpectedOutputsFragment.graphql";
import type { PlaygroundDatasetExamplesTableExpectedOutputsRefetchQuery } from "./__generated__/PlaygroundDatasetExamplesTableExpectedOutputsRefetchQuery.graphql";
import type { PlaygroundDatasetExamplesTableFragment$key } from "./__generated__/PlaygroundDatasetExamplesTableFragment.graphql";
import type { PlaygroundDatasetExamplesTableQuery } from "./__generated__/PlaygroundDatasetExamplesTableQuery.graphql";
import type { PlaygroundDatasetExamplesTableRefetchQuery } from "./__generated__/PlaygroundDatasetExamplesTableRefetchQuery.graphql";
import type {
  ExperimentsOverDatasetInput,
  PlaygroundDatasetExamplesTableSubscription as PlaygroundDatasetExamplesTableSubscriptionType,
} from "./__generated__/PlaygroundDatasetExamplesTableSubscription.graphql";
import PlaygroundDatasetExamplesTableSubscription from "./__generated__/PlaygroundDatasetExamplesTableSubscription.graphql";
import { DecisionResult } from "./DecisionResult";
import {
  getEvaluatorTaskAnnotation,
  PlaygroundEvaluatorColumnHeader,
  PlaygroundEvaluatorExampleCell,
  PlaygroundExpectedOutputsProvider,
  PlaygroundExpectedOutputsStatus,
  usePlaygroundExpectedOutputs,
} from "./evaluatorCells";
import { getEvaluatorTaskName } from "./evaluators/evaluatorTaskSnapshot";
import {
  ANNOTATIONS_KEY,
  getDisplayedMetadata,
  getExampleColumnLabels,
  getExampleColumnVisibility,
  hasDisplayableMetadata,
} from "./exampleColumns";
import {
  type PlaygroundExampleTableRow,
  EditExampleCellButton,
  getNewPlaygroundExampleTemplate,
  PlaygroundExampleEditContent,
  PlaygroundExampleRowActionsCell,
  PlaygroundExamplesEditToolbar,
  restoreHiddenMetadata,
  toEditableMetadata,
} from "./examplesEditing";
import {
  createExperimentsOverDatasetRouter,
  type ExperimentsOverDatasetEvent,
} from "./experimentsOverDatasetEvents";
import {
  getExperimentsOverDatasetInput,
  type PlaygroundEvaluatorMappings,
} from "./experimentsOverDatasetInput";
import {
  InstanceVariablesProvider,
  useInstanceVariables,
} from "./InstanceVariablesContext";
import {
  type ExperimentRunAnnotation,
  type ExperimentRunCost,
  type ExampleRunData,
  getExperimentRunCost,
  makeExpandedCellKey,
  type Span,
  usePlaygroundDatasetExamplesTableContext,
} from "./PlaygroundDatasetExamplesTableContext";
import { usePlaygroundDatasetExamplesTablePreferences } from "./PlaygroundDatasetExamplesTablePreferences";
import { PlaygroundErrorWrap } from "./PlaygroundErrorWrap";
import { PlaygroundExampleRowCell } from "./PlaygroundExampleRowCell";
import { PlaygroundExperimentCompareSlideover } from "./PlaygroundExperimentCompareSlideover";
import { PlaygroundInstanceRunAggregates } from "./PlaygroundInstanceRunAggregates";
import { PlaygroundOutputHeader } from "./PlaygroundOutputHeader";
import { PlaygroundRunTraceDetailsDialog } from "./PlaygroundRunTraceDialog";
import type { PartialOutputToolCall } from "./PlaygroundToolCall";
import { PlaygroundToolCall } from "./PlaygroundToolCall";
import { extractRootVariable } from "./playgroundUtils";

const PAGE_SIZE = 10;
// Wide enough for a two-digit row number over a small play button.
const ROW_COLUMN_WIDTH = 56;
const AGGREGATE_EXPERIMENT_METRICS_THROTTLE_MS = 2000;

/**
 * Maximum number of dataset examples to sample for extracting available paths
 * for template variable autocomplete. Higher values provide more complete
 * autocomplete suggestions but increase computation time.
 */
const MAX_EXAMPLES_FOR_PATH_EXTRACTION = 10;

const outputContentCSS = css`
  flex: none;
  padding: var(--global-dimension-size-200);
`;

/**
 * Get possible variable names based on the template variables path.
 *
 * @param datasetExample - The full dataset example with input, output, and metadata
 * @param templateVariablesPath - The path prefix for template variables
 * @returns Array of possible variable names
 */
function getPossibleVariablesForPath({
  datasetExample,
  templateVariablesPath,
}: {
  datasetExample: { input: unknown; output: unknown; metadata: unknown };
  templateVariablesPath: string | null;
}): string[] {
  // TODO: dynamically parse all valid root-level paths from the dataset example
  // instead of hardcoding these known keys
  const templateVariablesContext = {
    input: datasetExample.input,
    reference: datasetExample.output,
    metadata: datasetExample.metadata,
  };

  // Look up the object at the path and return its keys
  // When path is empty, getValueAtPath returns the whole context object
  const targetObject = getValueAtPath(
    templateVariablesContext,
    templateVariablesPath ?? ""
  );
  if (isStringKeyedObject(targetObject)) {
    return Object.keys(targetObject);
  }
  return [];
}

/**
 * Displays the status indicator in the cell header based on run state.
 * - Completed: Shows latency, token count, and cost stats
 * - Generating: Shows progress circle with "Generating..." text
 * - Cancelled: Shows stop icon with "Cancelled" text
 */
function CellRunStatus({
  span,
  isRunning,
}: {
  span: Span | null | undefined;
  isRunning: boolean;
}) {
  if (span) {
    return (
      <Flex direction="row" gap="size-100" alignItems="center" height="100%">
        <LatencyText latencyMs={span.latencyMs || 0} size="S" />
        <SpanTokenCount
          tokenCountTotal={span.tokenCountTotal || 0}
          nodeId={span.id}
        />
        <SpanTokenCosts
          totalCost={span.costSummary?.total?.cost || 0}
          spanNodeId={span.id}
        />
      </Flex>
    );
  }

  if (isRunning) {
    return (
      <Flex direction="row" gap="size-100" alignItems="center">
        <ProgressCircle isIndeterminate size="S" aria-label="Generating" />
        <Text color="text-500" fontStyle="italic">
          Generating...
        </Text>
      </Flex>
    );
  }

  return (
    <Flex
      direction="row"
      gap="size-100"
      alignItems="center"
      css={css`
        color: var(--global-text-color-500);
      `}
    >
      <Icon svg={<Icons.MinusCircle />} />
      <Text color="inherit">Cancelled</Text>
    </Flex>
  );
}

function EmptyExampleOutput({
  isRunning,
  instanceVariables,
  datasetExample,
  templateVariablesPath,
  evaluatorOutputConfigs,
  isExpanded,
  onExpandedChange,
}: {
  isRunning: boolean;
  instanceVariables: string[];
  datasetExample: { input: unknown; output: unknown; metadata: unknown };
  templateVariablesPath: string | null;
  evaluatorOutputConfigs: AnnotationConfig[];
  isExpanded: boolean;
  onExpandedChange: (isExpanded: boolean) => void;
}) {
  // Build the template variables context matching the backend mapping
  // (output is renamed to reference)
  const templateVariablesContext = useMemo(
    () => ({
      input: datasetExample.input,
      reference: datasetExample.output,
      metadata: datasetExample.metadata,
    }),
    [datasetExample]
  );

  // Get the target object based on the template variables path
  const targetObject = useMemo((): Record<string, unknown> => {
    if (!templateVariablesPath) {
      return templateVariablesContext as Record<string, unknown>;
    }
    const value = getValueAtPath(
      templateVariablesContext,
      templateVariablesPath
    );
    return isStringKeyedObject(value) ? value : {};
  }, [templateVariablesContext, templateVariablesPath]);

  // Get possible variables based on the path
  const possibleVariables = useMemo(() => {
    return getPossibleVariablesForPath({
      datasetExample,
      templateVariablesPath,
    });
  }, [datasetExample, templateVariablesPath]);

  const missingVariables = useMemo(() => {
    // Extract root variable from paths (e.g., "input.input.messages" -> "input")
    // and check if the root variable exists in the target object
    return instanceVariables.filter((variable) => {
      const rootVariable = extractRootVariable(variable);
      return targetObject[rootVariable] == null;
    });
  }, [targetObject, instanceVariables]);

  let cellTopContent: ReactNode | null = <Text color="text-500">Ready</Text>;
  let content: ReactNode | null = (
    <Text color="text-500">Press run to generate</Text>
  );
  if (isRunning) {
    content = <ParagraphSkeleton lines={4} />;
    cellTopContent = (
      <Flex direction="row" gap="size-100" alignItems="center">
        <Icon svg={<Icons.Loader />} />
        <Text color="text-500">Queued</Text>
      </Flex>
    );
  }
  if (missingVariables.length > 0) {
    cellTopContent = <Text color="danger">Missing variables</Text>;
    content = (
      <PlaygroundErrorWrap>
        {`Dataset is missing input for variable${missingVariables.length > 1 ? "s" : ""}: ${missingVariables.join(
          ", "
        )}.${
          possibleVariables.length > 0
            ? ` Possible inputs start with: ${possibleVariables.join(", ")}`
            : " No inputs found in dataset example."
        }`}
      </PlaygroundErrorWrap>
    );
  }
  return (
    <Flex direction="column" height="100%">
      <CellTop>{cellTopContent}</CellTop>
      <ExpandableContent
        height={CELL_PRIMARY_CONTENT_HEIGHT}
        isExpanded={isExpanded}
        onExpandedChange={onExpandedChange}
      >
        <div css={outputContentCSS}>{content}</div>
      </ExpandableContent>
      <ExperimentRunCellAnnotationsList
        annotations={[]}
        annotationConfigs={evaluatorOutputConfigs}
        executionState={isRunning ? "running" : "idle"}
      />
    </Flex>
  );
}

/**
 * A decision run's answers, in the order and with the labels of the decision
 * the column runs. Only cells with answers subscribe to the draft, so typing
 * in the decision does not re-render the column's empty cells.
 */
function ExampleDecisionResult({
  instanceId,
  answers,
}: {
  instanceId: number;
  answers: unknown;
}) {
  // Label the outputs from the request that ran, not the live draft.
  const decisionPrompt = usePlaygroundContext(
    (state) =>
      selectPlaygroundInstance(instanceId)(state)?.decisionRunRequest ??
      selectPlaygroundInstanceDecisionPrompt(instanceId)(state)
  );
  return (
    <DecisionResult
      output={JSON.stringify({ answers })}
      request={decisionPrompt ?? null}
      showUsage={false}
    />
  );
}

function ExampleOutputContent({
  instanceId,
  exampleData,
  repetitionNumber,
  setRepetitionNumber,
  totalRepetitions,
  onViewExperimentRunDetailsPress,
  onViewTracePress,
  evaluatorOutputConfigs,
  isRunning,
  isExpanded,
  onExpandedChange,
}: {
  instanceId: number;
  exampleData: ExampleRunData;
  repetitionNumber: number;
  setRepetitionNumber: (n: SetStateAction<number>) => void;
  totalRepetitions: number;
  onViewExperimentRunDetailsPress: () => void;
  onViewTracePress: (
    traceId: string,
    projectId: string,
    evaluatorName?: string
  ) => void;
  evaluatorOutputConfigs: AnnotationConfig[];
  isRunning: boolean;
  isExpanded: boolean;
  onExpandedChange: (isExpanded: boolean) => void;
}) {
  const {
    span,
    content,
    toolCalls,
    errorMessage,
    experimentRunId,
    evaluations,
    decisionAnswers,
  } = exampleData;
  const hasSpan = span != null;
  const hasExperimentRun = experimentRunId != null;
  const spanControls = useMemo(() => {
    return (
      <>
        {totalRepetitions > 1 && (
          <ExperimentRepetitionSelector
            repetitionNumber={repetitionNumber}
            totalRepetitions={totalRepetitions}
            setRepetitionNumber={setRepetitionNumber}
          />
        )}
        <TooltipTrigger isDisabled={!hasExperimentRun}>
          <IconButton
            size="S"
            aria-label="View experiment run details"
            isDisabled={!hasExperimentRun}
            onPress={onViewExperimentRunDetailsPress}
          >
            <Icon svg={<Icons.Expand />} />
          </IconButton>
          <Tooltip>
            <TooltipArrow />
            view experiment run
          </Tooltip>
        </TooltipTrigger>
        <TooltipTrigger isDisabled={!hasSpan}>
          <IconButton
            size="S"
            aria-label="View run trace"
            isDisabled={!hasSpan}
            onPress={() => {
              if (span) {
                onViewTracePress(span.context.traceId, span.project.id);
              }
            }}
          >
            <Icon svg={<Icons.Trace />} />
          </IconButton>
          <Tooltip>
            <TooltipArrow />
            view run trace
          </Tooltip>
        </TooltipTrigger>
      </>
    );
  }, [
    hasExperimentRun,
    hasSpan,
    repetitionNumber,
    setRepetitionNumber,
    span,
    totalRepetitions,
    onViewExperimentRunDetailsPress,
    onViewTracePress,
  ]);

  const { successfulEvaluations, evaluationErrors } = useMemo(() => {
    const successful: AnnotationWithTrace[] = [];
    const errors: AnnotationError[] = [];

    for (const e of evaluations ?? []) {
      if (e.error != null) {
        errors.push({
          evaluatorName: e.evaluatorName,
          message: e.error,
          trace: e.trace,
        });
      } else if (e.experimentRunEvaluation != null) {
        const evaluation = e.experimentRunEvaluation;
        successful.push({
          ...evaluation,
          trace: e.trace,
        });
      }
    }

    return { successfulEvaluations: successful, evaluationErrors: errors };
  }, [evaluations]);

  return (
    <Flex direction="column" height="100%">
      <CellTop extra={spanControls}>
        <CellRunStatus span={span} isRunning={isRunning} />
      </CellTop>
      <ExpandableContent
        height={CELL_PRIMARY_CONTENT_HEIGHT}
        isExpanded={isExpanded}
        onExpandedChange={onExpandedChange}
      >
        <div css={outputContentCSS}>
          <Flex direction={"column"} gap="size-100">
            {errorMessage != null ? (
              <PlaygroundErrorWrap key="error-message">
                {errorMessage}
              </PlaygroundErrorWrap>
            ) : null}
            {content != null ? (
              <DynamicContent value={content} mode="streaming" key="content" />
            ) : null}
            {decisionAnswers != null ? (
              <ExampleDecisionResult
                key="decision"
                instanceId={instanceId}
                answers={decisionAnswers}
              />
            ) : null}
            {toolCalls != null && Object.keys(toolCalls).length > 0
              ? Object.values(toolCalls)
                  .filter((tc): tc is PartialOutputToolCall => tc != null)
                  .map((toolCall) => (
                    <View key={toolCall.id}>
                      <PlaygroundToolCall toolCall={toolCall} />
                    </View>
                  ))
              : null}
          </Flex>
        </div>
      </ExpandableContent>
      <ExperimentRunCellAnnotationsList
        annotations={successfulEvaluations}
        annotationErrors={evaluationErrors}
        annotationConfigs={evaluatorOutputConfigs}
        executionState={isRunning ? "running" : "idle"}
        onTraceClick={({ traceId, projectId, annotationName }) => {
          if (traceId && projectId) {
            onViewTracePress(traceId, projectId, annotationName);
          }
        }}
      />
    </Flex>
  );
}

const MemoizedExampleOutputCell = memo(function ExampleOutputCell({
  isRunning,
  instanceId,
  exampleId,
  datasetExample,
  templateVariablesPath,
  onViewExperimentRunDetailsPress,
  onViewTracePress,
  evaluatorOutputConfigs,
}: {
  instanceId: number;
  exampleId: string;
  isRunning: boolean;
  datasetExample: { input: unknown; output: unknown; metadata: unknown };
  templateVariablesPath: string | null;
  onViewExperimentRunDetailsPress: (exampleId: string) => void;
  onViewTracePress: (
    traceId: string,
    projectId: string,
    evaluatorName?: string
  ) => void;
  evaluatorOutputConfigs: AnnotationConfig[];
}) {
  const instanceVariables = useInstanceVariables(instanceId);
  const [repetitionNumber, setRepetitionNumber] = useState(1);
  const totalRepetitions = usePlaygroundDatasetExamplesTableContext(
    (state) => state.repetitions
  );
  const examplesByRepetitionNumber = usePlaygroundDatasetExamplesTableContext(
    (store) => store.exampleResponsesMap[instanceId]?.[exampleId]
  );
  const expandedCellKey = makeExpandedCellKey(
    instanceId,
    exampleId,
    repetitionNumber
  );
  const isExpanded = usePlaygroundDatasetExamplesTableContext(
    (state) => state.expandedCells[expandedCellKey] ?? false
  );
  const setExpandedCell = usePlaygroundDatasetExamplesTableContext(
    (state) => state.setExpandedCell
  );
  const onExpandedChange = useCallback(
    (expanded: boolean) => {
      setExpandedCell({
        instanceId,
        exampleId,
        repetitionNumber,
        isExpanded: expanded,
      });
    },
    [setExpandedCell, instanceId, exampleId, repetitionNumber]
  );
  const exampleData = useMemo(() => {
    return examplesByRepetitionNumber?.[repetitionNumber];
  }, [examplesByRepetitionNumber, repetitionNumber]);
  const onViewDetails = useCallback(
    () => onViewExperimentRunDetailsPress(exampleId),
    [onViewExperimentRunDetailsPress, exampleId]
  );
  return exampleData == null ? (
    <EmptyExampleOutput
      isRunning={isRunning}
      instanceVariables={instanceVariables}
      datasetExample={datasetExample}
      templateVariablesPath={templateVariablesPath}
      evaluatorOutputConfigs={evaluatorOutputConfigs}
      isExpanded={isExpanded}
      onExpandedChange={onExpandedChange}
    />
  ) : (
    <ExampleOutputContent
      instanceId={instanceId}
      exampleData={exampleData}
      repetitionNumber={repetitionNumber}
      totalRepetitions={totalRepetitions}
      setRepetitionNumber={setRepetitionNumber}
      onViewExperimentRunDetailsPress={onViewDetails}
      onViewTracePress={onViewTracePress}
      evaluatorOutputConfigs={evaluatorOutputConfigs}
      isRunning={isRunning}
      isExpanded={isExpanded}
      onExpandedChange={onExpandedChange}
    />
  );
});

/** The editor's title: the column, and that the example is new when it is. */
function getEditTitle(
  column: string,
  row: Pick<PlaygroundExampleTableRow, "isNew">
): string {
  return row.isNew ? `Edit ${column} · new example` : `Edit ${column}`;
}

/** Names a row for the edit trigger's accessible name. */
function getEditRowLabel(row: {
  index: number;
  original: Pick<PlaygroundExampleTableRow, "isNew">;
}): string {
  return row.original.isNew ? "new example" : `example ${row.index + 1}`;
}

// un-memoized normal table body component - see memoized version below
function TableBody<T extends RowData>({
  table,
  tableContainerRef,
  estimatedRowHeight,
  deletedRowIds,
  selectedRowId,
  onRowClick,
}: {
  table: Table<T>;
  tableContainerRef: RefObject<HTMLDivElement | null>;
  estimatedRowHeight: number;
  /** Rows an edit session has removed, struck through until saved. */
  deletedRowIds?: ReadonlySet<string>;
  /** The row whose example is open in the compare slideover */
  selectedRowId?: string | null;
  /**
   * Called with a row's ID when the row itself, not a control in it, is
   * clicked. Omitted while rows have no run details to open.
   */
  onRowClick?: (rowId: string) => void;
}) {
  const rows = table.getRowModel().rows;
  // eslint-disable-next-line react/incompatible-library
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => tableContainerRef.current,
    estimateSize: () => estimatedRowHeight,
    overscan: 5,
  });
  const virtualRows = virtualizer.getVirtualItems();
  const totalHeight = virtualizer.getTotalSize();
  const spacerRowHeight = useMemo(() => {
    return totalHeight - virtualRows.reduce((acc, item) => acc + item.size, 0);
  }, [totalHeight, virtualRows]);

  return (
    <tbody>
      {virtualRows.map((virtualRow, index) => {
        const row = rows[virtualRow.index];
        const compareRowProps =
          onRowClick != null
            ? getCompareRowProps({ rowId: row.id, selectedRowId, onRowClick })
            : undefined;
        return (
          <tr
            key={row.id}
            data-deleted={deletedRowIds?.has(row.id) || undefined}
            {...compareRowProps}
            style={{
              ...compareRowProps?.style,
              height: `${virtualRow.size}px`,
              transform: `translateY(${
                virtualRow.start - index * virtualRow.size
              }px)`,
            }}
          >
            {row.getVisibleCells().map((cell) => {
              return (
                <td
                  key={cell.id}
                  style={{
                    padding: 0,
                    verticalAlign: "top",
                    width: `calc(var(--col-${cell.column.id}-size) * 1px)`,
                    maxWidth: `calc(var(--col-${cell.column.id}-size) * 1px)`,
                    minWidth: 0,
                    // allow long text with no symbols or spaces to wrap
                    // otherwise, it will prevent the cell from shrinking
                    // an alternative solution would be to set a max-width and allow
                    // the cell to scroll itself
                    wordBreak: "break-all",
                  }}
                >
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              );
            })}
          </tr>
        );
      })}
      <tr>
        <td
          style={{
            height: `${spacerRowHeight}px`,
            padding: 0,
          }}
          colSpan={table.getAllColumns().length}
        />
      </tr>
    </tbody>
  );
}
// special memoized wrapper for our table body that we will use during column resizing
export const MemoizedTableBody = memo(
  TableBody,
  (prev, next) =>
    prev.table.options.data === next.table.options.data &&
    prev.selectedRowId === next.selectedRowId &&
    prev.onRowClick === next.onRowClick
) as typeof TableBody;

function PlaygroundInstanceOutputColumnHeader({
  instanceId,
  index,
  experimentId,
  isRunning,
  evaluatorOutputConfigs,
}: {
  instanceId: number;
  index: number;
  experimentId: string | null | undefined;
  isRunning: boolean;
  evaluatorOutputConfigs: readonly AnnotationConfig[];
}) {
  return (
    <Flex direction="column" gap="size-50" width="100%">
      <PlaygroundOutputHeader instanceId={instanceId} index={index} />
      <PlaygroundInstanceRunAggregates
        instanceId={instanceId}
        experimentId={experimentId}
        isRunning={isRunning}
        annotationConfigs={evaluatorOutputConfigs}
      />
    </Flex>
  );
}

/**
 * Mounts `playground.expectedOutput.set` while the table shows a dataset.
 * Only here are the rows' revision ids and the expected-output writer, and
 * PXI's write goes out at once instead of waiting for the batching delay.
 * Registered once per table mount; the rows are read fresh through a ref.
 */
function PlaygroundExpectedOutputAgentOperation({
  examples,
}: {
  examples: ReadonlyArray<ExpectedOutputExampleRow>;
}) {
  const agentStore = useAgentStore();
  const playgroundStore = usePlaygroundStore();
  const { saveNow } = usePlaygroundExpectedOutputs();
  const examplesRef = useRef(examples);
  useEffect(() => {
    examplesRef.current = examples;
  });
  useEffect(
    () =>
      registerUIOperations({
        agentStore,
        operations: [
          {
            descriptor: setExpectedOutputOperation,
            handler: createSetExpectedOutputClientAction({
              playgroundStore,
              getExamples: () => examplesRef.current,
              saveNow,
            }),
          },
        ],
      }),
    [agentStore, playgroundStore, saveNow]
  );

  return null;
}

export function PlaygroundDatasetExamplesTable({
  datasetId,
  splitIds,
  evaluatorMappings,
  evaluatorOutputConfigs,
  onHasMetadataChange,
  editStore,
}: {
  datasetId: string;
  splitIds?: string[];
  evaluatorOutputConfigs: AnnotationConfig[];
  /**
   * Record of evaluator id to name and input mappings
   */
  evaluatorMappings: PlaygroundEvaluatorMappings;
  /**
   * Called with whether a loaded example has metadata to show, for the
   * toolbar's column selector, which has no rows of its own to look at.
   */
  onHasMetadataChange: (hasMetadata: boolean) => void;
  /** The session that edits the examples in place; see the Edit button. */
  editStore: EditableTableStore<PlaygroundExampleTableRow>;
}) {
  const environment = useRelayEnvironment();
  // Everything below hangs off the instances' shape: which tasks there are,
  // which are running, which experiment each produced. A run streams one
  // store write per result into the progress counters, so those are ignored
  // here or every result would rebuild the columns and re-render every cell.
  const instances = usePlaygroundContext(
    (state) => state.instances,
    arePlaygroundInstancesEqualExceptProgress
  );
  const columnLabels = getExampleColumnLabels(getPlaygroundMode(instances));
  const selectedExampleId =
    useExperimentCompareSlideoverState().state.selectedExampleId;
  const [, updateSearchParams] = useStableSearchParams();
  // The example drawer would cover the slideover, so opening an example's
  // run details closes it in the same URL change.
  const openExampleRunDetails = useCallback(
    (exampleId: string) => {
      updateSearchParams({
        update: (currentSearchParams) => {
          currentSearchParams.delete("exampleId");
          return applyExperimentCompareSlideoverState({
            searchParams: currentSearchParams,
            changes: { selectedExampleId: exampleId },
          });
        },
        replace: (currentSearchParams) =>
          parseExperimentCompareSlideoverState(currentSearchParams)
            .selectedExampleId != null,
      });
    },
    [updateSearchParams]
  );
  const [selectedTraceInfo, setSelectedTraceInfo] =
    useState<SelectedTraceDetails | null>(null);
  // Stable, so the memoized cells keep their memo when the columns rebuild.
  const handleViewTracePress = useCallback(
    (traceId: string, projectId: string, evaluatorName?: string) => {
      setSelectedTraceInfo({
        traceId,
        projectId,
        title: evaluatorName
          ? `Evaluator Trace: ${evaluatorName}`
          : "Experiment Run Trace",
      });
    },
    []
  );
  // Scopes the autocomplete paths and the prompt cells' variable checks to
  // where the page's kind of task reads its variables from.
  const templateVariablesPath = usePlaygroundContext((state) =>
    getTemplateVariablesPath({
      stateByDatasetId: state.stateByDatasetId,
      datasetId,
      mode: getPlaygroundMode(state.instances),
    })
  );
  const setAvailablePaths = usePlaygroundContext(
    (state) => state.setAvailablePaths
  );
  const numEnabledEvaluators = evaluatorOutputConfigs.length;
  const annotationListHeight =
    calculateAnnotationListHeight(numEnabledEvaluators);

  const setInstanceExperiment = usePlaygroundContext(
    (state) => state.setInstanceExperiment
  );

  const runPlaygroundInstances = usePlaygroundContext(
    (state) => state.runPlaygroundInstances
  );

  const recordSessionRunUsages = usePlaygroundContext(
    (state) => state.recordSessionRunUsages
  );

  const updateExampleData = usePlaygroundDatasetExamplesTableContext(
    (state) => state.updateExampleData
  );

  const resetInstanceData = usePlaygroundDatasetExamplesTableContext(
    (state) => state.resetInstanceData
  );
  const resetExampleData = usePlaygroundDatasetExamplesTableContext(
    (state) => state.resetExampleData
  );
  const appendExampleDataToolCallChunk =
    usePlaygroundDatasetExamplesTableContext(
      (state) => state.appendExampleDataToolCallChunk
    );
  const appendExampleDataTextChunk = usePlaygroundDatasetExamplesTableContext(
    (state) => state.appendExampleDataTextChunk
  );
  const appendExampleDataEvaluationChunk =
    usePlaygroundDatasetExamplesTableContext(
      (state) => state.appendExampleDataEvaluationChunk
    );
  const addRunAnnotations = usePlaygroundDatasetExamplesTableContext(
    (state) => state.addRunAnnotations
  );
  const addRunCosts = usePlaygroundDatasetExamplesTableContext(
    (state) => state.addRunCosts
  );
  const setRowRunExperiment = usePlaygroundDatasetExamplesTableContext(
    (state) => state.setRowRunExperiment
  );
  const hasExampleResponses = usePlaygroundDatasetExamplesTableContext(
    (state) =>
      Object.values(state.exampleResponsesMap).some(
        (responses) => responses != null && Object.keys(responses).length > 0
      )
  );

  const pendingExperimentRunAnnotations = useRef<ExperimentRunAnnotation[]>([]);
  const pendingExperimentRunCosts = useRef<ExperimentRunCost[]>([]);

  const recordCostsInSession = useCallback(
    (costs: ExperimentRunCost[]) => {
      recordSessionRunUsages(
        costs.flatMap(({ spanId, instanceId, cost, tokenCountTotal }) =>
          spanId == null
            ? []
            : [
                {
                  spanId,
                  instanceId,
                  usage: { cost, tokenCount: tokenCountTotal },
                },
              ]
        )
      );
    },
    [recordSessionRunUsages]
  );

  // Throttled to avoid re-rendering aggregate statistics with every eval chunk;
  // instead updates at most once per AGGREGATE_EXPERIMENT_METRICS_THROTTLE_MS for readability.
  const flushPendingExperimentMetrics = useMemo(
    () =>
      throttle(
        // the refs are read when the throttled flush runs, not during render
        // eslint-disable-next-line react/refs
        () => {
          const annotations = pendingExperimentRunAnnotations.current;
          pendingExperimentRunAnnotations.current = [];
          if (annotations.length > 0) {
            addRunAnnotations(annotations);
          }

          const costs = pendingExperimentRunCosts.current;
          pendingExperimentRunCosts.current = [];
          if (costs.length > 0) {
            addRunCosts(costs);
            recordCostsInSession(costs);
          }
        },
        AGGREGATE_EXPERIMENT_METRICS_THROTTLE_MS,
        { leading: true, trailing: true }
      ),
    [addRunAnnotations, addRunCosts, recordCostsInSession]
  );
  const handleExperimentRunAnnotation = useCallback(
    (annotation: ExperimentRunAnnotation) => {
      pendingExperimentRunAnnotations.current.push(annotation);
      flushPendingExperimentMetrics();
    },
    [flushPendingExperimentMetrics]
  );
  const handleExperimentRunCost = useCallback(
    (cost: ExperimentRunCost) => {
      pendingExperimentRunCosts.current.push(cost);
      flushPendingExperimentMetrics();
    },
    [flushPendingExperimentMetrics]
  );
  const resetPendingExperimentMetrics = useCallback(() => {
    flushPendingExperimentMetrics.cancel();
    pendingExperimentRunAnnotations.current = [];
    // The column aggregates drop these, but the runs finished and were billed.
    recordCostsInSession(pendingExperimentRunCosts.current);
    pendingExperimentRunCosts.current = [];
  }, [flushPendingExperimentMetrics, recordCostsInSession]);

  useEffect(() => {
    return () => {
      flushPendingExperimentMetrics.flush();
      flushPendingExperimentMetrics.cancel();
    };
  }, [flushPendingExperimentMetrics]);

  const setRepetitions = usePlaygroundDatasetExamplesTableContext(
    (state) => state.setRepetitions
  );
  const repetitions = usePlaygroundContext((state) => state.repetitions);

  const [, setSearchParams] = useSearchParams();
  const hasSomeRunIds = instances.some(
    (instance) => instance.activeRunId !== null
  );

  const credentials = useCredentialsContext((state) => state);
  const markPlaygroundInstanceComplete = usePlaygroundContext(
    (state) => state.markPlaygroundInstanceComplete
  );
  const playgroundStore = usePlaygroundStore();

  const [apiError, setApiError] = useState<string | null>(null);

  const { dataset } = useLazyLoadQuery<PlaygroundDatasetExamplesTableQuery>(
    graphql`
      query PlaygroundDatasetExamplesTableQuery(
        $datasetId: ID!
        $splitIds: [ID!]
      ) {
        dataset: node(id: $datasetId) {
          ...PlaygroundDatasetExamplesTableFragment
            @arguments(splitIds: $splitIds)
          ...PlaygroundDatasetExamplesTableExpectedOutputsFragment
            @arguments(splitIds: $splitIds)
          ... on Dataset {
            exampleCount(splitIds: $splitIds)
          }
        }
      }
    `,
    { datasetId, splitIds: splitIds ?? null }
  );

  const exampleCount = dataset.exampleCount ?? 0;
  const evaluatorCount = Object.keys(evaluatorMappings).length;

  const incrementRunsCompleted = usePlaygroundContext(
    (state) => state.incrementRunsCompleted
  );
  const incrementRunsFailed = usePlaygroundContext(
    (state) => state.incrementRunsFailed
  );
  const incrementEvalsCompleted = usePlaygroundContext(
    (state) => state.incrementEvalsCompleted
  );
  const incrementEvalsFailed = usePlaygroundContext(
    (state) => state.incrementEvalsFailed
  );
  const initExperimentRunProgress = usePlaygroundContext(
    (state) => state.initExperimentRunProgress
  );

  const applyEvent = useCallback(
    (event: ExperimentsOverDatasetEvent) => {
      switch (event.type) {
        case "experimentStarted": {
          // A row run is a spot check beside the column's experiment, so the
          // column keeps its link to the last full run.
          const runExampleIds = playgroundStore.getState().runExampleIds;
          if (runExampleIds == null) {
            setInstanceExperiment(event.instanceId, {
              id: event.experimentId,
              isEphemeral: !playgroundStore.getState().recordExperiments,
            });
          } else {
            setRowRunExperiment({
              instanceId: event.instanceId,
              exampleIds: runExampleIds,
              experimentId: event.experimentId,
            });
          }

          return;
        }
        case "experimentFailed":
          setApiError(event.message);

          return;
        case "runCompleted": {
          const { instanceId, exampleId, repetitionNumber, span } = event;
          // A decision run streams nothing; its answers arrive with the run.
          const isDecision = isDecisionInstance(
            playgroundStore
              .getState()
              .instances.find((instance) => instance.id === instanceId)
          );
          updateExampleData({
            instanceId,
            exampleId,
            repetitionNumber,
            patch: {
              span,
              experimentRunId: event.experimentRunId,
              ...(isDecision ? { decisionAnswers: event.decisionAnswers } : {}),
            },
          });
          handleExperimentRunCost(getExperimentRunCost(instanceId, span));
          incrementRunsCompleted(instanceId);

          return;
        }

        case "runFailed": {
          const { instanceId, exampleId, repetitionNumber, span } = event;
          updateExampleData({
            instanceId,
            exampleId,
            repetitionNumber,
            patch: {
              errorMessage: event.message,
              span,
              experimentRunId: event.experimentRunId,
            },
          });

          if (span) {
            handleExperimentRunCost(getExperimentRunCost(instanceId, span));
          }

          incrementRunsFailed(instanceId);

          return;
        }

        case "textChunk": {
          const { instanceId, exampleId, repetitionNumber } = event;
          appendExampleDataTextChunk({
            instanceId,
            exampleId,
            repetitionNumber,
            textChunk: event.content,
          });

          return;
        }

        case "toolCallChunk": {
          const { instanceId, exampleId, repetitionNumber } = event;
          appendExampleDataToolCallChunk({
            instanceId,
            exampleId,
            repetitionNumber,
            toolCallChunk: event.toolCallChunk,
          });

          return;
        }

        case "evaluation": {
          const { instanceId, exampleId, repetitionNumber, evaluationChunk } =
            event;

          appendExampleDataEvaluationChunk({
            instanceId,
            exampleId,
            repetitionNumber,
            evaluationChunk,
          });
          handleExperimentRunAnnotation({
            instanceId,
            annotationName: evaluationChunk.evaluatorName,
            score: evaluationChunk.experimentRunEvaluation?.score ?? null,
          });

          if (evaluationChunk.error != null) {
            incrementEvalsFailed(instanceId);
          } else {
            incrementEvalsCompleted(instanceId);
          }

          return;
        }

        default:
          assertUnreachable(event);
      }
    },
    [
      handleExperimentRunAnnotation,
      handleExperimentRunCost,
      appendExampleDataTextChunk,
      appendExampleDataToolCallChunk,
      appendExampleDataEvaluationChunk,
      incrementEvalsCompleted,
      incrementEvalsFailed,
      incrementRunsCompleted,
      incrementRunsFailed,
      playgroundStore,
      setInstanceExperiment,
      setRowRunExperiment,
      updateExampleData,
    ]
  );

  useEffect(() => {
    if (!hasSomeRunIds) {
      return undefined;
    }

    const runningInstances = playgroundStore
      .getState()
      .instances.filter((instance) => instance.activeRunId != null);

    const runningInstanceIds = runningInstances.map((instance) => instance.id);
    // A row run covers one example: only that row's cells start over, and the
    // column keeps its experiment link.
    const runExampleIds = playgroundStore.getState().runExampleIds;
    // clear the previous run's error as a new run starts
    // eslint-disable-next-line react/set-state-in-effect
    setApiError(null);
    resetPendingExperimentMetrics();

    if (runExampleIds) {
      resetExampleData({
        instanceIds: runningInstanceIds,
        exampleIds: runExampleIds,
      });
    } else {
      resetInstanceData(runningInstanceIds);
    }

    setRepetitions(repetitions);
    const runExampleCount = runExampleIds?.length ?? exampleCount;

    for (const instance of runningInstances) {
      if (!runExampleIds) {
        setInstanceExperiment(instance.id, null);
      }

      initExperimentRunProgress(instance.id, {
        totalRuns: runExampleCount * repetitions,
        runsCompleted: 0,
        runsFailed: 0,
        // An evaluator task's verdicts are its runs; only a prompt task has
        // dataset evaluators scoring its outputs afterwards.
        totalEvals:
          instance.task.type === "evaluator"
            ? 0
            : runExampleCount * repetitions * evaluatorCount,
        evalsCompleted: 0,
        evalsFailed: 0,
      });
    }

    const finish = () => {
      flushPendingExperimentMetrics.flush();

      for (const instanceId of runningInstanceIds) {
        markPlaygroundInstanceComplete(instanceId);
      }
    };

    let input: ExperimentsOverDatasetInput;

    try {
      input = getExperimentsOverDatasetInput({
        playgroundStore,
        credentials,
        datasetId,
        splitIds,
        evaluatorMappings,
        instanceIds: runningInstanceIds,
      });
    } catch (error) {
      // A task that cannot be sent (an incomplete judge prompt, say) ends the
      // run before it starts, with the reason where run errors show.
      setApiError(error instanceof Error ? error.message : String(error));
      finish();

      return undefined;
    }

    // One subscription carries every task's experiment; the router tells the
    // payloads apart by the experiments the server opens the stream with.
    const router = createExperimentsOverDatasetRouter(runningInstanceIds);

    const subscription =
      requestSubscription<PlaygroundDatasetExamplesTableSubscriptionType>(
        environment,
        {
          subscription: PlaygroundDatasetExamplesTableSubscription,
          variables: { input },
          onNext: (response) => {
            const event = response
              ? router.route(response.experimentsOverDataset)
              : null;

            if (event) {
              applyEvent(event);
            }
          },
          onCompleted: finish,
          onError: (error) => {
            finish();

            const errorMessages =
              getErrorMessagesFromRelaySubscriptionError(error);

            setApiError(
              errorMessages != null && errorMessages.length > 0
                ? errorMessages.join("\n")
                : error.message
            );
          },
        }
      );

    playgroundStore.getState().consumeNextExperimentScaffold();
    return () => {
      resetPendingExperimentMetrics();
      subscription.dispose();
    };
  }, [
    applyEvent,
    credentials,
    datasetId,
    splitIds,
    environment,
    evaluatorCount,
    evaluatorMappings,
    exampleCount,
    hasSomeRunIds,
    initExperimentRunProgress,
    markPlaygroundInstanceComplete,
    resetPendingExperimentMetrics,
    flushPendingExperimentMetrics,
    playgroundStore,
    repetitions,
    resetExampleData,
    resetInstanceData,
    setInstanceExperiment,
    setRepetitions,
  ]);

  // Use useState + callback ref instead of useRef so that the component
  // re-renders when the container element mounts (needed for virtualizer)
  const [_tableContainerEl, setTableContainerEl] =
    useState<HTMLDivElement | null>(null);
  const tableContainerRef = useRef<HTMLDivElement | null>(null);
  const tableContainerCallbackRef = useCallback((el: HTMLDivElement | null) => {
    tableContainerRef.current = el;
    setTableContainerEl(el);
  }, []);

  const { data, loadNext, hasNext, isLoadingNext, refetch } =
    usePaginationFragment<
      PlaygroundDatasetExamplesTableRefetchQuery,
      PlaygroundDatasetExamplesTableFragment$key
    >(
      graphql`
        fragment PlaygroundDatasetExamplesTableFragment on Dataset
        @refetchable(queryName: "PlaygroundDatasetExamplesTableRefetchQuery")
        @argumentDefinitions(
          datasetVersionId: { type: "ID" }
          splitIds: { type: "[ID!]" }
          after: { type: "String", defaultValue: null }
          first: { type: "Int", defaultValue: 20 }
        ) {
          examples(
            datasetVersionId: $datasetVersionId
            splitIds: $splitIds
            first: $first
            after: $after
          ) @connection(key: "PlaygroundDatasetExamplesTable_examples") {
            edges {
              example: node {
                id
                externalId
                revision {
                  input
                  output
                  metadata
                  revisionId
                  expectedOutputs {
                    annotationName
                    label
                    score
                    explanation
                  }
                }
              }
            }
          }
        }
      `,
      dataset
    );

  // Every example's expected outputs, read apart from the paginated rows so
  // the evaluator headers count the whole dataset, up to the first 1000
  // examples. The items are the rows' own example records, so a save, which
  // returns the examples it wrote, updates them in the store.
  const [expectedOutputsData, refetchExpectedOutputs] = useRefetchableFragment<
    PlaygroundDatasetExamplesTableExpectedOutputsRefetchQuery,
    PlaygroundDatasetExamplesTableExpectedOutputsFragment$key
  >(
    graphql`
      fragment PlaygroundDatasetExamplesTableExpectedOutputsFragment on Dataset
      @refetchable(
        queryName: "PlaygroundDatasetExamplesTableExpectedOutputsRefetchQuery"
      )
      @argumentDefinitions(splitIds: { type: "[ID!]" }) {
        exampleCount(splitIds: $splitIds)
        allExamples: examples(splitIds: $splitIds, first: 1000) {
          pageInfo {
            hasNextPage
          }
          edges {
            example: node {
              id
              revision {
                expectedOutputs {
                  annotationName
                  label
                  score
                  explanation
                }
              }
            }
          }
        }
      }
    `,
    dataset
  );

  const expectedOutputExamples = useMemo(
    () =>
      expectedOutputsData.allExamples.edges.map(({ example }) => ({
        id: example.id,
        expectedOutputs: example.revision.expectedOutputs,
      })),
    [expectedOutputsData.allExamples.edges]
  );

  type TableRow = PlaygroundExampleTableRow;

  // The examples as saved. While they are being edited the table shows a
  // different list, built below.
  const savedRows = useMemo(
    (): TableRow[] =>
      data.examples.edges.map((edge) => {
        const example = edge.example;
        const revision = example.revision;
        return {
          id: example.id,
          externalId: example.externalId,
          input: revision.input,
          output: revision.output,
          metadata: revision.metadata,
          hiddenMetadata: null,
          isNew: false,
          revisionId: revision.revisionId,
          expectedOutputs: revision.expectedOutputs,
        };
      }),
    [data]
  );

  const revisionIdByExampleId = useMemo(
    () => new Map(savedRows.map((row) => [row.id, row.revisionId])),
    [savedRows]
  );

  // Whether the metadata cells leave the `annotations` key out; a per-browser
  // setting behind the toolbar's gear.
  const hideAnnotations = usePreferencesContext(
    (state) => state.hideExpectedAnnotationsInMetadata
  );

  const editMode = useStore(editStore, (state) => state.mode);
  const addedRows = useStore(editStore, (state) => state.addedRows);
  const deletedRowIds = useStore(editStore, (state) => state.deletedRowIds);
  const isEditingExamples = editMode !== "read";
  const isSavingExamples = editMode === "saving";

  // Whether the session's rows hide the annotations is fixed when the session
  // starts. Pending edits are snapshots of what the cells showed, so the
  // preference changing underneath them would mislay the hidden part on save.
  // Outside a session it follows the preference, adjusted during render so
  // the rows below never see a stale value.
  const [hidesAnnotationsForEditing, setHidesAnnotationsForEditing] =
    useState(hideAnnotations);
  if (!isEditingExamples && hidesAnnotationsForEditing !== hideAnnotations) {
    setHidesAnnotationsForEditing(hideAnnotations);
  }

  // In an edit session the new examples lead, and each saved example's
  // metadata is the metadata as its column shows it, with anything hidden
  // kept aside for the save. Removed examples stay, struck through.
  const tableData = useMemo(
    (): TableRow[] =>
      isEditingExamples
        ? [
            ...addedRows,
            ...savedRows.map((row) => ({
              ...row,
              ...toEditableMetadata(row.metadata, {
                hideAnnotations: hidesAnnotationsForEditing,
              }),
            })),
          ]
        : savedRows,
    [isEditingExamples, addedRows, savedRows, hidesAnnotationsForEditing]
  );

  const rowsById = useMemo(
    () => new Map(tableData.map((row) => [row.id, row])),
    [tableData]
  );
  const transformDiff = useCallback(
    (diff: EditableTableDiff<TableRow>) =>
      restoreHiddenMetadata(diff, rowsById),
    [rowsById]
  );
  const newExampleTemplate = useMemo(
    () => getNewPlaygroundExampleTemplate(savedRows),
    [savedRows]
  );

  // The metadata column shows itself while a loaded example has metadata and
  // no column choice is stored; the toolbar's selector shows the same state.
  const hasMetadata = useMemo(
    () =>
      tableData.some((row) =>
        hasDisplayableMetadata(row.metadata, { hideAnnotations })
      ),
    [tableData, hideAnnotations]
  );

  useEffect(() => {
    onHasMetadataChange(hasMetadata);
  }, [hasMetadata, onHasMetadataChange]);

  const storedVisibility = usePlaygroundDatasetExamplesTablePreferences(
    (state) => state.columnVisibility
  );

  const setColumnVisibility = usePlaygroundDatasetExamplesTablePreferences(
    (state) => state.setColumnVisibility
  );

  const columnVisibility = useMemo(
    () => getExampleColumnVisibility({ hasMetadata, storedVisibility }),
    [hasMetadata, storedVisibility]
  );

  const reloadExamples = useCallback(() => {
    refetch({}, { fetchPolicy: "network-only" });
    refetchExpectedOutputs({}, { fetchPolicy: "network-only" });
  }, [refetch, refetchExpectedOutputs]);

  // After a save: the rows are re-read from the new version, then the edit
  // session ends, so the pending edits never flicker away before their saved
  // counterparts render.
  const finishEditingWithReload = useCallback(
    () =>
      new Promise<void>((resolve, reject) => {
        refetchExpectedOutputs({}, { fetchPolicy: "network-only" });
        refetch(
          {},
          {
            fetchPolicy: "network-only",
            onComplete: (error) => (error ? reject(error) : resolve()),
          }
        );
      }).then(() => editStore.getState().finishSaving()),
    [refetch, refetchExpectedOutputs, editStore]
  );

  const navigationItems = useMemo(
    () =>
      savedRows.map((row) => ({
        exampleId: row.id,
        exampleExternalId: row.externalId,
      })),
    [savedRows]
  );
  // Rows open their run details once a run has produced any, and not while
  // their cells are being edited.
  const canOpenRunDetails =
    !isEditingExamples && (hasSomeRunIds || hasExampleResponses);
  const onRowClick = canOpenRunDetails ? openExampleRunDetails : undefined;

  // Compute and cache available paths for template autocomplete when examples are loaded
  // or when templateVariablesPath changes (which scopes the paths)
  useEffect(() => {
    if (tableData.length > 0) {
      const examples = tableData.map((row) => ({
        input: row.input,
        reference: row.output,
        metadata: row.metadata,
      }));
      const paths = extractPathsFromDatasetExamples(
        examples,
        templateVariablesPath,
        MAX_EXAMPLES_FOR_PATH_EXTRACTION
      );
      setAvailablePaths({ availablePaths: paths, datasetId });
    } else {
      // Clear paths when dataset becomes empty to avoid stale autocomplete suggestions
      setAvailablePaths({ availablePaths: [], datasetId });
    }
  }, [tableData, datasetId, templateVariablesPath, setAvailablePaths]);

  const playgroundInstanceOutputColumns = useMemo((): ColumnDef<TableRow>[] => {
    return instances.map((instance, index) => {
      const isRunning = instance.activeRunId !== null;
      const experimentId = instance.experiment?.id ?? null;
      const evaluator = getPlaygroundEvaluatorTask(instance);

      if (evaluator) {
        const label = getInstanceLabel(index);
        const evaluatorName = getEvaluatorTaskName(evaluator, index);

        const annotation = getEvaluatorTaskAnnotation({
          evaluator,
          position: index,
        });

        return {
          id: `instance-${instance.id}`,
          header: () => (
            <PlaygroundEvaluatorColumnHeader
              instanceId={instance.id}
              index={index}
              name={evaluatorName}
              annotationName={annotation.name}
              annotationConfig={annotation.config}
              output={annotation.output}
              experimentId={experimentId}
              exampleCount={expectedOutputExamples.length}
              examples={expectedOutputExamples}
              truncatedExampleCount={
                expectedOutputsData.allExamples.pageInfo.hasNextPage
                  ? expectedOutputsData.exampleCount
                  : null
              }
              isRunning={isRunning}
              canRun={!hasSomeRunIds && !isEditingExamples}
              onRun={() => runPlaygroundInstances([instance.id])}
            />
          ),
          cell: ({ row }) => (
            <PlaygroundEvaluatorExampleCell
              instanceId={instance.id}
              label={label}
              evaluatorName={evaluatorName}
              annotationName={annotation.name}
              output={annotation.output}
              exampleId={row.original.id}
              position={row.index + 1}
              expectedOutputs={row.original.expectedOutputs}
              isRunning={isRunning}
              canAnnotate={!isEditingExamples}
              onViewTracePress={handleViewTracePress}
            />
          ),
          size: 320,
        };
      }

      return {
        id: `instance-${instance.id}`,
        header: () => (
          <PlaygroundInstanceOutputColumnHeader
            instanceId={instance.id}
            index={index}
            experimentId={experimentId}
            isRunning={isRunning}
            evaluatorOutputConfigs={evaluatorOutputConfigs}
          />
        ),

        cell: ({ row }) => {
          return (
            <MemoizedExampleOutputCell
              instanceId={instance.id}
              exampleId={row.original.id}
              isRunning={isRunning}
              datasetExample={row.original}
              templateVariablesPath={templateVariablesPath}
              evaluatorOutputConfigs={evaluatorOutputConfigs}
              onViewExperimentRunDetailsPress={openExampleRunDetails}
              onViewTracePress={handleViewTracePress}
            />
          );
        },
        size: 500,
      };
    });
  }, [
    hasSomeRunIds,
    isEditingExamples,
    instances,
    runPlaygroundInstances,
    templateVariablesPath,
    handleViewTracePress,
    openExampleRunDetails,
    evaluatorOutputConfigs,
    expectedOutputExamples,
    expectedOutputsData.allExamples.pageInfo.hasNextPage,
    expectedOutputsData.exampleCount,
  ]);

  const runningInstanceIds = useMemo(
    () =>
      instances
        .filter((instance) => instance.activeRunId != null)
        .map((instance) => instance.id),
    [instances]
  );

  const columns: ColumnDef<TableRow>[] = useMemo(
    () => [
      // The row's own column: its number, and the play button that runs
      // every task on just this example.
      {
        id: "row",
        header: () => <VisuallyHidden>Example</VisuallyHidden>,
        size: ROW_COLUMN_WIDTH,
        minSize: ROW_COLUMN_WIDTH,
        enableResizing: false,
        cell: ({ row }) =>
          isEditingExamples ? (
            <PlaygroundExampleRowActionsCell
              row={row.original}
              position={row.index + 1}
              editStore={editStore}
            />
          ) : (
            <PlaygroundExampleRowCell
              exampleId={row.original.id}
              position={row.index + 1}
              runningInstanceIds={runningInstanceIds}
              canRun={!hasSomeRunIds}
              onRun={() =>
                runPlaygroundInstances(undefined, {
                  exampleIds: [row.original.id],
                })
              }
            />
          ),
      },
      {
        header: columnLabels.input,
        accessorKey: "input",
        cell: (context) =>
          isEditingExamples ? (
            <EditableJSONCell
              {...context}
              columnId="input"
              requireObject
              title={getEditTitle("input", context.row.original)}
              rowLabel={getEditRowLabel(context.row)}
            >
              {(value) => (
                <PlaygroundExampleEditContent
                  label={columnLabels.input}
                  value={value}
                  height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
                />
              )}
            </EditableJSONCell>
          ) : (
            <ExperimentInputCell
              exampleId={context.row.original.id}
              externalId={context.row.original.externalId}
              value={context.row.original.input}
              height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
              onExpand={() => {
                setSearchParams((prev) => {
                  prev.set("exampleId", context.row.original.id);
                  return prev;
                });
              }}
              extra={
                <EditExampleCellButton
                  rowId={context.row.original.id}
                  columnId="input"
                  columnLabel={columnLabels.input}
                  position={context.row.index + 1}
                  editStore={editStore}
                  isDisabled={hasSomeRunIds}
                />
              }
            />
          ),
        size: 200,
      },
      {
        header: () => (
          <Flex direction="column" gap="size-50">
            <span>{columnLabels.output}</span>
            <ExperimentCostAndLatencySummary
              executionState="idle"
              isPlaceholder={true}
            />
            <ExperimentAnnotationAggregates
              executionState="idle"
              annotationConfigs={evaluatorOutputConfigs}
              isPlaceholder={true}
            />
          </Flex>
        ),
        accessorKey: "output",
        cell: (context) =>
          isEditingExamples ? (
            <EditableJSONCell
              {...context}
              columnId="output"
              requireObject
              title={getEditTitle(columnLabels.output, context.row.original)}
              rowLabel={getEditRowLabel(context.row)}
            >
              {(value) => (
                <PlaygroundExampleEditContent
                  label={columnLabels.output}
                  value={value}
                  height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
                />
              )}
            </EditableJSONCell>
          ) : (
            <ExperimentReferenceOutputCell
              value={context.row.original.output}
              height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
              label={columnLabels.output}
              extra={
                <EditExampleCellButton
                  rowId={context.row.original.id}
                  columnId="output"
                  columnLabel={columnLabels.output}
                  position={context.row.index + 1}
                  editStore={editStore}
                  isDisabled={hasSomeRunIds}
                />
              }
            />
          ),
        size: 200,
      },
      {
        header: columnLabels.metadata,
        accessorKey: "metadata",
        cell: (context) => {
          if (isEditingExamples) {
            // The row's metadata is already the displayed metadata here; what
            // was hidden rides along in `hiddenMetadata` and returns on save.
            return (
              <EditableJSONCell
                {...context}
                columnId="metadata"
                requireObject
                title={getEditTitle("metadata", context.row.original)}
                rowLabel={getEditRowLabel(context.row)}
              >
                {(value) => (
                  <PlaygroundExampleEditContent
                    label={columnLabels.metadata}
                    value={value}
                    height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
                  />
                )}
              </EditableJSONCell>
            );
          }

          const { value, isHidingAnnotations } = getDisplayedMetadata(
            context.row.original.metadata,
            { hideAnnotations }
          );

          return (
            <ExperimentMetadataCell
              value={value}
              height={CELL_PRIMARY_CONTENT_HEIGHT + annotationListHeight}
              extra={
                <>
                  {isHidingAnnotations ? <HiddenAnnotationsNotice /> : null}
                  <EditExampleCellButton
                    rowId={context.row.original.id}
                    columnId="metadata"
                    columnLabel={columnLabels.metadata}
                    position={context.row.index + 1}
                    editStore={editStore}
                    isDisabled={hasSomeRunIds}
                  />
                </>
              }
            />
          );
        },
        size: 200,
      },
      ...playgroundInstanceOutputColumns,
    ],
    [
      columnLabels,
      annotationListHeight,
      editStore,
      evaluatorOutputConfigs,
      hasSomeRunIds,
      hideAnnotations,
      isEditingExamples,
      playgroundInstanceOutputColumns,
      runningInstanceIds,
      runPlaygroundInstances,
      setSearchParams,
    ]
  );
  const table = useTable({
    features: appTableFeatures,
    columns,
    data: tableData,
    // rows keep the order they are given in
    manualSorting: true,
    // Edits are keyed by row id, so the rows must be too.
    getRowId: (row) => row.id,
    meta: { editing: { store: editStore } },
    state: { columnVisibility },
    onColumnVisibilityChange: setColumnVisibility,
    columnResizeMode: "onChange",
  });
  const rows = table.getRowModel().rows;
  const isEmpty = rows.length === 0;

  const estimatedRowHeight = calculateEstimatedRowHeight(numEnabledEvaluators);

  const fetchMoreOnBottomReached = useCallback(
    (containerRefElement?: HTMLDivElement | null) => {
      if (containerRefElement) {
        const { scrollHeight, scrollTop, clientHeight } = containerRefElement;
        // once the user has scrolled within 300px of the bottom of the table, fetch more data if there is any
        // Not while a save is in flight: the rows are about to be re-read.
        if (
          scrollHeight - scrollTop - clientHeight < 300 &&
          !isLoadingNext &&
          !isSavingExamples &&
          hasNext
        ) {
          loadNext(PAGE_SIZE);
        }
      }
    },
    [hasNext, isLoadingNext, isSavingExamples, loadNext]
  );

  /**
   * Instead of calling `column.getSize()` on every render for every header
   * and especially every data cell (very expensive),
   * we calculate all column sizes at once at the root table level
   * and pass the column sizes down as CSS variables to the <table> element.
   * @see https://tanstack.com/table/latest/docs/framework/react/examples/column-resizing-performant
   */
  const columnSizeVars: { [key: string]: number } = {};
  for (const header of table.getFlatHeaders()) {
    columnSizeVars[`--header-${header.id}-size`] = header.getSize();
    columnSizeVars[`--col-${header.column.id}-size`] = header.column.getSize();
  }

  return (
    <InstanceVariablesProvider>
      <PlaygroundExpectedOutputsProvider
        datasetId={datasetId}
        getRevisionId={(exampleId) => revisionIdByExampleId.get(exampleId)}
      >
        <PlaygroundExpectedOutputAgentOperation examples={tableData} />
        {apiError && (
          <Alert
            variant="danger"
            banner
            dismissable
            onDismissClick={() => setApiError(null)}
          >
            {apiError}
          </Alert>
        )}
        <PlaygroundExpectedOutputsStatus onReloadExamples={reloadExamples} />
        {isEditingExamples ? (
          <PlaygroundExamplesEditToolbar
            datasetId={datasetId}
            editStore={editStore}
            newExampleTemplate={newExampleTemplate}
            onSaved={finishEditingWithReload}
            transformDiff={transformDiff}
          />
        ) : null}
        <div
          css={css`
            flex: 1 1 auto;
            overflow: auto;
            height: 100%;
            scrollbar-gutter: stable;
          `}
          ref={tableContainerCallbackRef}
          onScroll={(e) => fetchMoreOnBottomReached(e.currentTarget)}
        >
          <table
            css={css(
              isEditingExamples ? editableTableCSS : tableCSS,
              borderedTableCSS
            )}
            style={{
              ...columnSizeVars,
              width: table.getTotalSize(),
              minWidth: "100%",
            }}
          >
            <thead>
              {table.getHeaderGroups().map((headerGroup) => (
                <tr key={headerGroup.id}>
                  {headerGroup.headers.map((header) => (
                    <th
                      key={header.id}
                      style={{
                        width: `calc(var(--header-${header?.id}-size) * 1px)`,
                      }}
                    >
                      <div>
                        {flexRender(
                          header.column.columnDef.header,
                          header.getContext()
                        )}
                      </div>
                      <div
                        {...{
                          onMouseDown: header.getResizeHandler(),
                          onTouchStart: header.getResizeHandler(),
                          className: `resizer ${
                            header.column.getIsResizing() ? "isResizing" : ""
                          }`,
                        }}
                      />
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            {isEmpty ? (
              <TableEmpty />
            ) : table.state.columnResizing.isResizingColumn ? (
              <MemoizedTableBody
                table={table}
                tableContainerRef={tableContainerRef}
                estimatedRowHeight={estimatedRowHeight}
                deletedRowIds={deletedRowIds}
                selectedRowId={selectedExampleId}
                onRowClick={onRowClick}
              />
            ) : (
              <TableBody
                table={table}
                tableContainerRef={tableContainerRef}
                estimatedRowHeight={estimatedRowHeight}
                deletedRowIds={deletedRowIds}
                selectedRowId={selectedExampleId}
                onRowClick={onRowClick}
              />
            )}
          </table>
          <ViewportModalOverlay
            isOpen={selectedTraceInfo !== null}
            onOpenChange={(isOpen) => {
              if (!isOpen) {
                setSelectedTraceInfo(null);
                setSearchParams(
                  (prev) => {
                    const newParams = new URLSearchParams(prev);
                    newParams.delete(SELECTED_SPAN_NODE_ID_PARAM);

                    return newParams;
                  },
                  { replace: true }
                );
              }
            }}
          >
            <ViewportModal size="fullscreen">
              {selectedTraceInfo && (
                <PlaygroundRunTraceDetailsDialog
                  traceId={selectedTraceInfo.traceId}
                  projectId={selectedTraceInfo.projectId}
                  title={selectedTraceInfo.title}
                />
              )}
            </ViewportModal>
          </ViewportModalOverlay>
        </div>
        <PlaygroundExperimentCompareSlideover
          datasetId={datasetId}
          navigationItems={navigationItems}
          totalItemCount={exampleCount}
          hasMoreItems={hasNext}
          isLoadingMoreItems={isLoadingNext}
          onLoadMoreItems={() => loadNext(PAGE_SIZE)}
          onOpenTrace={setSelectedTraceInfo}
        />
      </PlaygroundExpectedOutputsProvider>
    </InstanceVariablesProvider>
  );
}

/**
 * Says that the metadata cell leaves out the `annotations` key, why, and
 * where to turn that off.
 */
function HiddenAnnotationsNotice() {
  return (
    <TooltipTrigger>
      <IconButton
        size="S"
        aria-label={`The "${ANNOTATIONS_KEY}" key is hidden in this cell`}
      >
        <Icon svg={<Icons.Info />} />
      </IconButton>
      <Tooltip>
        <TooltipArrow />
        The &quot;{ANNOTATIONS_KEY}&quot; key is hidden. It holds the expected
        outputs recorded for evaluators. Turn off &quot;Hide expected
        annotations&quot; in the experiment settings to see it.
      </Tooltip>
    </TooltipTrigger>
  );
}

// eslint-disable-next-line @typescript-eslint/no-unused-expressions
graphql`
  subscription PlaygroundDatasetExamplesTableSubscription(
    $input: ExperimentsOverDatasetInput!
  ) {
    experimentsOverDataset(input: $input) {
      __typename
      ... on TextChunk {
        experimentId
        datasetExampleId
        repetitionNumber
        content
      }
      ... on ToolCallChunk {
        experimentId
        datasetExampleId
        repetitionNumber
        id
        function {
          name
          arguments
        }
      }
      ... on ChatCompletionSubscriptionExperiment {
        experimentId
        experiment {
          id
        }
      }
      ... on ChatCompletionSubscriptionResult {
        experimentId
        datasetExampleId
        repetitionNumber
        span {
          id
          tokenCountTotal
          costSummary {
            total {
              cost
            }
          }
          latencyMs
          project {
            id
          }
          context {
            traceId
          }
        }
        experimentRun {
          id
          output
        }
      }
      ... on ChatCompletionSubscriptionError {
        experimentId
        datasetExampleId
        repetitionNumber
        message
        span {
          id
          tokenCountTotal
          costSummary {
            total {
              cost
            }
          }
          latencyMs
          project {
            id
          }
          context {
            traceId
          }
        }
        experimentRun {
          id
        }
      }
      ... on EvaluationChunk {
        experimentId
        datasetExampleId
        repetitionNumber
        evaluatorName
        experimentRunEvaluation {
          ...decisionAnnotation_annotation @relay(mask: false)
          id
          name
          label
          score
          annotatorKind
          explanation
          metadata
          startTime
        }
        trace {
          traceId
          projectId
        }
        error
      }
    }
  }
`;
