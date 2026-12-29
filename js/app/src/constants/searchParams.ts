/**
 * The search param that contains the span node id of the selected span.
 * This is used to highlight the selected span in trace details views.
 */
export const SELECTED_SPAN_NODE_ID_PARAM = "selectedSpanNodeId";

/**
 * The applied span filter DSL condition. Absent means no condition was applied
 * here, which lets the view seed its own default.
 */
export const SPAN_FILTER_CONDITION_PARAM = "spanFilterCondition";

/** The applied trace filter condition on the traces tab; absent means none. */
export const TRACE_FILTER_CONDITION_PARAM = "traceFilterCondition";

/** The applied session filter condition on the sessions tab; absent means none. */
export const SESSION_FILTER_CONDITION_PARAM = "sessionFilterCondition";

/** The applied experiment filter condition on a dataset's experiments tab; absent means none. */
export const EXPERIMENT_FILTER_CONDITION_PARAM = "experimentFilterCondition";

/**
 * The search param that contains the selected session details sub-view.
 * This is used to preserve the active session tab across reloads and links.
 */
export const SESSION_VIEW_PARAM = "sessionView";

/**
 * The search param that contains the selected trace id within a session
 * details view. Used to preserve and restore the selected turn across
 * navigation.
 */
export const SELECTED_TRACE_ID_PARAM = "selectedTraceId";

/**
 * The repeated search param that lists the OpenTelemetry trace IDs shown side
 * by side in the compare traces view, in display order (left to right), e.g.
 * `?traceId=a&traceId=b`. Each compared trace's selected span is carried by
 * the matching position of the repeated {@link SELECTED_SPAN_NODE_ID_PARAM}.
 */
export const COMPARE_TRACE_ID_PARAM = "traceId";

/**
 * Search params scoped to a specific selection within trace/session detail
 * views. These are dropped when navigating away from a selection while
 * recreatable params (such as the time range) are preserved.
 */
export const SELECTION_SCOPED_SEARCH_PARAMS = [
  SELECTED_TRACE_ID_PARAM,
  SELECTED_SPAN_NODE_ID_PARAM,
  COMPARE_TRACE_ID_PARAM,
] as const;

/**
 * Optional search param that contains UI metadata for the selected tracing
 * time range key. Canonical URL state lives in the start/end params below.
 */
export const TIME_RANGE_KEY_PARAM = "timeRangeKey";

/**
 * The canonical ISO datetime lower bound for the tracing time range.
 */
export const TIME_RANGE_START_PARAM = "timeRangeStart";

/**
 * The canonical ISO datetime upper bound for the tracing time range.
 */
export const TIME_RANGE_END_PARAM = "timeRangeEnd";

/**
 * The search param that holds the label ids used to filter a list of resources
 * (e.g. prompts or datasets). Stored as a repeated param so multiple labels can
 * be selected, e.g. `?labelId=a&labelId=b`. Persisting to the URL makes the
 * label filter shareable and lets it survive reloads.
 */
export const LABEL_ID_PARAM = "labelId";

/**
 * The evaluator name search applied to an evaluators list. Absent means
 * unfiltered — a cleared search removes the param rather than writing an
 * empty one. Persisting to the URL makes the search shareable and lets the
 * route loader preload the already-filtered first page.
 */
export const EVALUATOR_FILTER_PARAM = "evaluatorsFilter";

export const CREATE_CODE_EVALUATOR_PARAM = "createCodeEvaluator";

export const CREATE_LLM_EVALUATOR_PARAM = "createLlmEvaluator";

/**
 * The template category the project evaluator gallery opens on. Uses the
 * stable GraphQL enum value rather than the display label.
 */
export const PROJECT_EVALUATOR_GALLERY_CATEGORY_PARAM = "category";

/** Ordered ProjectEvaluator Relay ids selected on the compare page. */
export const PROJECT_EVALUATOR_COMPARE_PARAM = "evaluatorId";

/** The matrix cell whose matching targets the compare page lists. */
export const PROJECT_EVALUATOR_COMPARE_SELECTION_PARAM = "compareSelection";

/** The result annotation name of the output a project evaluator's Evaluations tab shows. */
export const PROJECT_EVALUATOR_OUTPUT_PARAM = "evaluationOutput";

/** The label a project evaluator's Evaluations tab is filtered to. Absent means all. */
export const PROJECT_EVALUATOR_LABEL_PARAM = "evaluationLabel";

/**
 * Opens the versions aside on a dataset's examples tab when `true`. Closing
 * the aside drops it, since the aside otherwise starts closed.
 */
export const OPEN_VERSIONS_PARAM = "openVersions";

/**
 * The dataset example open in the experiment compare slideover. Absent means
 * the slideover is closed.
 */
export const SELECTED_EXAMPLE_ID_PARAM = "selectedExampleId";

/**
 * The compared experiment shown in the slideover's right lane. Absent, or no
 * longer one of the compared experiments, falls back to the first of them.
 */
export const COMPARE_LANE_EXPERIMENT_ID_PARAM = "compareLaneExperimentId";

/**
 * The experiment compare slideover's mode, `details` or `traces`. Absent
 * means `details`.
 */
export const EXPERIMENT_COMPARE_DETAILS_MODE_PARAM = "detailsMode";

/**
 * The 1-based repetition shown in the slideover's base lane. Absent means 1.
 */
export const BASE_LANE_REPETITION_PARAM = "baseRepetition";

/**
 * The 1-based repetition shown in the slideover's compare lane. Absent means 1.
 */
export const COMPARE_LANE_REPETITION_PARAM = "compareRepetition";
