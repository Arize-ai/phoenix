import { css } from "@emotion/react";
import {
  startTransition,
  Suspense,
  useCallback,
  useDeferredValue,
  useEffect,
  useEffectEvent,
  useRef,
  useState,
} from "react";
import { graphql, useLazyLoadQuery, useQueryLoader } from "react-relay";
import {
  Outlet,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router";

import {
  EdgeFade,
  LazyTabPanel,
  Skeleton,
  Tab,
  TabList,
  Tabs,
} from "@phoenix/components";
import { CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS } from "@phoenix/components/chart";
import {
  ConnectedTimeRangeSelector,
  type TimeRangeISOStrings,
  useTimeRange,
} from "@phoenix/components/datetime";
import { TopNavActions } from "@phoenix/components/nav";
import {
  CREATE_CODE_EVALUATOR_PARAM,
  CREATE_LLM_EVALUATOR_PARAM,
  SESSION_FILTER_CONDITION_PARAM,
  SPAN_FILTER_CONDITION_PARAM,
  TRACE_FILTER_CONDITION_PARAM,
} from "@phoenix/constants/searchParams";
import { useNotify } from "@phoenix/contexts/NotificationContext";
import {
  StreamStateProvider,
  useStreamState,
} from "@phoenix/contexts/StreamStateContext";
import { useProjectRootPath } from "@phoenix/hooks/useProjectRootPath";
import { AddProjectEvaluatorMenu } from "@phoenix/pages/project/evaluators/AddProjectEvaluatorMenu";
import {
  CreateProjectEvaluatorSlideover,
  type ProjectEvaluatorCreationMode,
} from "@phoenix/pages/project/evaluators/CreateProjectEvaluatorSlideover";
import {
  readFilterConditionParam,
  withFilterConditionParam,
} from "@phoenix/utils/filterConditionUtils";
import {
  clearSelectionScopedParams,
  withSearchParams,
} from "@phoenix/utils/urlUtils";

import type { ProjectOnboardingOverlay_project$key } from "./__generated__/ProjectOnboardingOverlay_project.graphql";
import type { ProjectPageQueriesProjectConfigQuery as ProjectPageProjectConfigQueryType } from "./__generated__/ProjectPageQueriesProjectConfigQuery.graphql";
import type { ProjectPageQueriesSessionsQuery as ProjectPageSessionsQueryType } from "./__generated__/ProjectPageQueriesSessionsQuery.graphql";
import type { ProjectPageQueriesSpansQuery as ProjectPageSpansQueryType } from "./__generated__/ProjectPageQueriesSpansQuery.graphql";
import type { ProjectPageQueriesTracesQuery as ProjectPageTracesQueryType } from "./__generated__/ProjectPageQueriesTracesQuery.graphql";
import type { ProjectPageQuery as ProjectPageQueryType } from "./__generated__/ProjectPageQuery.graphql";
import { ProjectOnboardingOverlay } from "./ProjectOnboardingOverlay";
import {
  ProjectPageQueriesProjectConfigQuery,
  ProjectPageQueriesSessionsQuery,
  ProjectPageQueriesSpansQuery,
  ProjectPageQueriesTracesQuery,
  ProjectPageQueryReferenceContext,
} from "./ProjectPageQueries";
import { ProjectTimeRangeControls } from "./ProjectTimeRangeControls";
import { DEFAULT_SPAN_FILTER_CONDITION } from "./spanFilterRootScopeConstants";
import { type SettledSpanFilterSeed, spanFilterSeed } from "./spanFilterSeed";

const mainCSS = css`
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  .tabs {
    flex: 1 1 auto;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    > div[role="tablist"] {
      flex: none;
    }
    .tabs__pane-container {
      flex: 1 1 auto;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      div[role="tabpanel"]:not([hidden]) {
        flex: 1 1 auto;
        display: flex;
        flex-direction: column;
        overflow: hidden;
      }
    }
  }
`;

const projectPageSkeletonCSS = css`
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: var(--global-dimension-size-100) var(--global-dimension-size-200)
    var(--global-dimension-size-200);
  .project-page-skeleton__strip {
    flex: none;
    box-sizing: border-box;
    height: ${CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS}px;
    padding-bottom: var(--global-dimension-size-200);
  }
  .project-page-skeleton__body {
    flex: 1 1 auto;
    min-height: 0;
  }
`;

/**
 * A loading placeholder for the project page: a block where the metric charts
 * strip stands on the table tabs, and one filling the rest of the page, which
 * stands in for a tab's table or the metrics page's charts alike.
 */
function ProjectPageSkeleton() {
  return (
    <div css={projectPageSkeletonCSS} className="project-page-skeleton">
      <div className="project-page-skeleton__strip">
        <Skeleton height="100%" borderRadius="medium" />
      </div>
      <EdgeFade edge="bottom" className="project-page-skeleton__body">
        <Skeleton height="100%" borderRadius="medium" />
      </EdgeFade>
    </div>
  );
}

/**
 * Puts tab-scoped actions on the tab header row. The row grows to fit the
 * padded action button while the tabs stay anchored to the bottom border,
 * and the bottom border moves here from the TabList.
 */
const tabBarRowCSS = css`
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  flex: none;
  border-bottom: 1px solid var(--tab-border-color);
  .project-tab-bar__actions {
    flex: none;
    padding: var(--global-dimension-size-100);
  }
`;

/** Must go on the TabList's own css prop to win against its base styles. */
const tabBarTabListCSS = css`
  flex: 1 1 auto;
  border-bottom: none;
`;

export function ProjectPage() {
  const { projectId } = useParams();
  const { timeRangeISOStrings } = useTimeRange();
  const deferredTimeRangeISOStrings = useDeferredValue(timeRangeISOStrings);
  return (
    <>
      <TopNavActions>
        <ConnectedTimeRangeSelector size="S" />
      </TopNavActions>
      <Suspense fallback={<ProjectPageSkeleton />}>
        <ProjectPageContent
          key={projectId}
          projectId={projectId as string}
          timeRangeISOStrings={deferredTimeRangeISOStrings}
        />
      </Suspense>
    </>
  );
}

const TABS = [
  "spans",
  "traces",
  "sessions",
  "config",
  "metrics",
  "evaluators",
] as const;

/**
 * Type guard for the tab path in the URL
 */
const isTab = (tab: string): tab is (typeof TABS)[number] => {
  return TABS.includes(tab as (typeof TABS)[number]);
};

const TAB_INDEX_MAP: Record<(typeof TABS)[number], number> = {
  spans: 0,
  traces: 1,
  sessions: 2,
  metrics: 3,
  config: 4,
  evaluators: 5,
};

const TAB_PATH_BY_INDEX = Object.fromEntries(
  Object.entries(TAB_INDEX_MAP).map(([tab, index]) => [index, tab])
) as Record<number, (typeof TABS)[number]>;

export function ProjectPageContent({
  projectId,
  timeRangeISOStrings,
}: {
  projectId: string;
  timeRangeISOStrings: TimeRangeISOStrings;
}) {
  return (
    <StreamStateProvider>
      <ProjectPageContentBody
        projectId={projectId}
        timeRangeISOStrings={timeRangeISOStrings}
      />
    </StreamStateProvider>
  );
}

/** Whether the URL already carries this span condition. */
function urlAlreadyHasSpanCondition(condition: string): boolean {
  return (
    new URLSearchParams(window.location.search).get(
      SPAN_FILTER_CONDITION_PARAM
    ) === condition
  );
}

/** Whether the URL already carries this traces or sessions condition. */
function urlAlreadyHasFilterCondition(
  param: string,
  condition: string
): boolean {
  return (
    readFilterConditionParam(
      new URLSearchParams(window.location.search),
      param
    ) === condition
  );
}

/**
 * The URL's condition when it needs no server answer, else null.
 *
 * Reads `location` rather than taking the search string, so the `useState`
 * initializers below close over nothing local. The React Compiler hoists those
 * initializers out of the component, and a captured local does not survive it.
 */
function settledSeedFromUrl(fallback: string): SettledSpanFilterSeed | null {
  const seed = spanFilterSeed(
    new URLSearchParams(window.location.search).get(
      SPAN_FILTER_CONDITION_PARAM
    ) ?? fallback
  );
  return seed.requiresServerValidation ? null : seed;
}

/**
 * The URL's traces or sessions condition when it needs no server answer, else
 * null. Only the empty condition qualifies. Reads `location` for the same
 * reason as `settledSeedFromUrl`.
 */
function settledConditionFromUrl(param: string): string | null {
  const condition = readFilterConditionParam(
    new URLSearchParams(window.location.search),
    param
  );
  return condition === "" ? "" : null;
}

/**
 * A streaming tab's panel: its route content under the onboarding guide. See
 * `ProjectOnboardingOverlay` for why the guide lives inside the panel.
 */
function StreamingTabPanel({
  id,
  project,
}: {
  id: "spans" | "traces" | "sessions";
  project: ProjectOnboardingOverlay_project$key;
}) {
  return (
    <LazyTabPanel padded={false} id={id}>
      <ProjectOnboardingOverlay project={project}>
        <Outlet />
      </ProjectOnboardingOverlay>
    </LazyTabPanel>
  );
}

export function LegacyTraceFilterParamNotice({
  isActive,
}: {
  isActive: boolean;
}) {
  const notify = useNotify();
  const [searchParams] = useSearchParams();
  const hasNotified = useRef(false);

  useEffect(() => {
    if (!isActive || !searchParams.has(SPAN_FILTER_CONDITION_PARAM)) {
      return;
    }
    if (!hasNotified.current) {
      hasNotified.current = true;
      notify({
        title: "Traces now use trace-level filters",
        message:
          "The span-level filter from this link still applies on the Spans tab.",
      });
    }
  }, [isActive, notify, searchParams]);

  return null;
}

function ProjectPageContentBody({
  projectId,
  timeRangeISOStrings,
}: {
  projectId: string;
  timeRangeISOStrings: TimeRangeISOStrings;
}) {
  const navigate = useNavigate();
  const { rootPath, tab } = useProjectRootPath();
  const [creationMode, setCreationMode] =
    useState<ProjectEvaluatorCreationMode | null>(null);
  const [searchParams, setSearchParams] = useSearchParams();
  const shouldOpenScratchFromUrl =
    searchParams.get(CREATE_LLM_EVALUATOR_PARAM) === "true";
  const shouldOpenNewCodeFromUrl =
    searchParams.get(CREATE_CODE_EVALUATOR_PARAM) === "true";
  const urlCreationMode: ProjectEvaluatorCreationMode | null =
    shouldOpenScratchFromUrl
      ? { kind: "scratch" }
      : shouldOpenNewCodeFromUrl
        ? { kind: "newCode" }
        : null;
  const activeCreationMode =
    tab === "evaluators" ? (creationMode ?? urlCreationMode) : null;
  const clearCreationMode = () => {
    setCreationMode(null);
    if (shouldOpenScratchFromUrl || shouldOpenNewCodeFromUrl) {
      setSearchParams(
        (previousSearchParams) => {
          const nextSearchParams = new URLSearchParams(previousSearchParams);
          nextSearchParams.delete(CREATE_LLM_EVALUATOR_PARAM);
          nextSearchParams.delete(CREATE_CODE_EVALUATOR_PARAM);
          return nextSearchParams;
        },
        { replace: true }
      );
    }
  };
  const data = useLazyLoadQuery<ProjectPageQueryType>(
    graphql`
      query ProjectPageQuery($id: ID!, $timeRange: TimeRange!) {
        project: node(id: $id) {
          ... on Project {
            ...ProjectStats_project
            ...ProjectTimeRangeControls_data
            ...ProjectOnboardingOverlay_project
          }
        }
      }
    `,
    {
      id: projectId as string,
      timeRange: timeRangeISOStrings,
    },
    {
      fetchPolicy: "store-and-network",
      fetchKey: `${projectId}-${timeRangeISOStrings.start}-${timeRangeISOStrings.end}`,
    }
  );
  const [tracesQueryReference, loadTracesQuery] =
    useQueryLoader<ProjectPageTracesQueryType>(ProjectPageQueriesTracesQuery);
  const [spansQueryReference, loadSpansQuery] =
    useQueryLoader<ProjectPageSpansQueryType>(ProjectPageQueriesSpansQuery);
  // Classified during the first render, not in the effect that follows it.
  // A condition needing no server answer must never leave the page in the
  // pending state, or the filter field mounts standalone for a frame and then
  // moves into the table.
  const [spansFilterSeed, setSpansFilterSeed] =
    useState<SettledSpanFilterSeed | null>(() =>
      settledSeedFromUrl(DEFAULT_SPAN_FILTER_CONDITION)
    );
  const [tracesFilterSeed, setTracesFilterSeed] = useState<string | null>(() =>
    settledConditionFromUrl(TRACE_FILTER_CONDITION_PARAM)
  );
  const [sessionsQueryReference, loadSessionsQuery] =
    useQueryLoader<ProjectPageSessionsQueryType>(
      ProjectPageQueriesSessionsQuery
    );
  const [sessionsFilterSeed, setSessionsFilterSeed] = useState<string | null>(
    () => settledConditionFromUrl(SESSION_FILTER_CONDITION_PARAM)
  );
  const [projectConfigQueryReference, loadProjectConfigQuery] =
    useQueryLoader<ProjectPageProjectConfigQueryType>(
      ProjectPageQueriesProjectConfigQuery
    );
  const tabIndex = isTab(tab) ? TAB_INDEX_MAP[tab] : 0;
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  // React Router recreates this setter on every location change. The resolvers
  // below are handed to the filter field, whose validation effect keys on their
  // identity -- depending on the setter directly would revalidate on every URL
  // write, and each pass would load and dispose another query.
  const setSearchParamsRef = useRef(setSearchParams);
  useEffect(() => {
    setSearchParamsRef.current = setSearchParams;
  }, [setSearchParams]);
  // Read at load time rather than depended on, so a live window sliding
  // forward does not reload the preload -- see the note on the tab loader.
  const timeRangeRef = useRef(timeRangeISOStrings);
  useEffect(() => {
    timeRangeRef.current = timeRangeISOStrings;
  }, [timeRangeISOStrings]);
  const spansQueryVariables = (
    id: string,
    seed: SettledSpanFilterSeed
  ): ProjectPageSpansQueryType["variables"] => ({
    id,
    timeRange: timeRangeRef.current,
    filterCondition: seed.condition || null,
    rootSpansOnly: seed.rootSpansOnly,
  });
  const tracesQueryVariables = (
    id: string,
    condition: string
  ): ProjectPageTracesQueryType["variables"] => ({
    id,
    timeRange: timeRangeRef.current,
    traceFilterCondition: condition || null,
  });
  const sessionsQueryVariables = (
    id: string,
    condition: string
  ): ProjectPageSessionsQueryType["variables"] => ({
    id,
    timeRange: timeRangeRef.current,
    sessionFilterCondition: condition || null,
  });

  // A preload answers for the data that existed when it was loaded. The active
  // tab's table refetches itself when the stream advances; an inactive tab's
  // preload cannot, so it is marked stale and refreshed in the background on
  // return. The retained rows render at once and the fresh ones replace them,
  // with no loading fallback and no re-validation of the filter.
  const stalePreloadsRef = useRef({
    spans: false,
    traces: false,
    sessions: false,
  });
  const { fetchKey } = useStreamState();
  const markInactivePreloadsStale = useEffectEvent(() => {
    stalePreloadsRef.current = {
      spans: tabIndex !== TAB_INDEX_MAP.spans,
      traces: tabIndex !== TAB_INDEX_MAP.traces,
      sessions: tabIndex !== TAB_INDEX_MAP.sessions,
    };
  });
  useEffect(() => {
    markInactivePreloadsStale();
  }, [fetchKey]);

  /**
   * Load the spans table from a condition whose validity and root scope are
   * both settled. Called for the conditions this app classifies itself, and by
   * `ProjectSpansPage` once the field has validated one it cannot.
   *
   * `persistToUrl` is false whenever the seed is not something the user asked
   * for -- a fallback after validation failed, or this tab's own default when
   * the URL named no condition. A fallback leaves the rejected text in the URL
   * so it stays visible and editable while the field reports why it failed; a
   * default is left out entirely, so the other tab does not inherit it.
   */
  const resolveSpansSeed = useCallback(
    (seed: SettledSpanFilterSeed, persistToUrl = true) => {
      startTransition(() => {
        setSpansFilterSeed(seed);
        // Before the new condition re-keys `SpanFiltersProvider` and it re-reads
        // the URL, or a condition typed while waiting loses to the stale one
        // still in the address bar. An empty condition is as writable as any
        // other -- a present-but-empty param means deliberately cleared, while
        // an absent one seeds the tab's default -- though when it arrived from
        // the URL the already-has-it check makes the write a no-op.
        if (persistToUrl && !urlAlreadyHasSpanCondition(seed.condition)) {
          setSearchParamsRef.current(
            (prev) => {
              const next = new URLSearchParams(prev);
              next.set(SPAN_FILTER_CONDITION_PARAM, seed.condition);
              return next;
            },
            { replace: true }
          );
        }
        stalePreloadsRef.current.spans = false;
        loadSpansQuery(spansQueryVariables(projectId, seed));
      });
    },
    [projectId, loadSpansQuery]
  );

  /**
   * Load the traces table from a validated condition. `persistToUrl` is false
   * for a fallback after a rejection, so the URL keeps the rejected text.
   */
  const resolveTracesSeed = useCallback(
    (condition: string, persistToUrl = true) => {
      startTransition(() => {
        setTracesFilterSeed(condition);
        if (
          persistToUrl &&
          !urlAlreadyHasFilterCondition(TRACE_FILTER_CONDITION_PARAM, condition)
        ) {
          setSearchParamsRef.current(
            (prev) =>
              withFilterConditionParam(
                prev,
                TRACE_FILTER_CONDITION_PARAM,
                condition
              ),
            { replace: true }
          );
        }
        stalePreloadsRef.current.traces = false;
        loadTracesQuery(tracesQueryVariables(projectId, condition));
      });
    },
    [projectId, loadTracesQuery]
  );

  /** The sessions counterpart of `resolveTracesSeed`. */
  const resolveSessionsSeed = useCallback(
    (condition: string, persistToUrl = true) => {
      startTransition(() => {
        setSessionsFilterSeed(condition);
        if (
          persistToUrl &&
          !urlAlreadyHasFilterCondition(
            SESSION_FILTER_CONDITION_PARAM,
            condition
          )
        ) {
          setSearchParamsRef.current(
            (prev) =>
              withFilterConditionParam(
                prev,
                SESSION_FILTER_CONDITION_PARAM,
                condition
              ),
            { replace: true }
          );
        }
        stalePreloadsRef.current.sessions = false;
        loadSessionsQuery(sessionsQueryVariables(projectId, condition));
      });
    },
    [projectId, loadSessionsQuery]
  );

  // Load the preloaded query backing the active tab's table. The time range is
  // read at load time (via an effect event, so it is not a reactive trigger)
  // rather than tracked as a dependency: live "last-N" windows slide forward on
  // a timer. Reloading a parent on every slide could replace the live
  // connection with stale rows (see issue #14216). The tables instead own
  // time-range and filter liveness through their own `refetch`; parent preloads
  // need only an initial window and reload solely on project or tab changes.
  const loadTableQueryForTab = useEffectEvent(
    (currentTabIndex: number, currentProjectId: string) => {
      if (currentTabIndex === TAB_INDEX_MAP.spans) {
        // A seed this app can classify loads now. Anything else needs the
        // server, and asking needs the filter field, which `ProjectSpansPage`
        // mounts on its own while this stays null. Nothing is fetched until
        // the condition is known good.
        const fromUrl = searchParams.get(SPAN_FILTER_CONDITION_PARAM);
        const seed = spanFilterSeed(fromUrl ?? DEFAULT_SPAN_FILTER_CONDITION);
        // Returning to a tab whose rows already answer this condition is not a
        // reason to reload it. Re-resolving would tear the table down and
        // rebuild it for the same result.
        if (
          spansQueryReference &&
          spansFilterSeed &&
          spansFilterSeed.condition === seed.condition
        ) {
          if (stalePreloadsRef.current.spans) {
            stalePreloadsRef.current.spans = false;
            loadSpansQuery(
              spansQueryVariables(currentProjectId, spansFilterSeed),
              {
                fetchPolicy: "store-and-network",
              }
            );
          }
          return;
        }
        if (seed.requiresServerValidation) {
          setSpansFilterSeed(null);
        } else {
          // Persist only a condition the URL already carried. The two tabs
          // share one param but default differently -- spans to root spans,
          // traces to every span -- so writing a tab's own default would
          // impose it on the other one at the next tab switch.
          resolveSpansSeed(seed, fromUrl !== null);
        }
      } else if (currentTabIndex === TAB_INDEX_MAP.traces) {
        const condition = readFilterConditionParam(
          searchParams,
          TRACE_FILTER_CONDITION_PARAM
        );
        if (tracesQueryReference && tracesFilterSeed === condition) {
          if (stalePreloadsRef.current.traces) {
            stalePreloadsRef.current.traces = false;
            loadTracesQuery(tracesQueryVariables(currentProjectId, condition), {
              fetchPolicy: "store-and-network",
            });
          }
          return;
        }
        if (condition === "") {
          resolveTracesSeed("", false);
        } else {
          setTracesFilterSeed(null);
        }
      } else if (currentTabIndex === TAB_INDEX_MAP.sessions) {
        const condition = readFilterConditionParam(
          searchParams,
          SESSION_FILTER_CONDITION_PARAM
        );
        if (sessionsQueryReference && sessionsFilterSeed === condition) {
          if (stalePreloadsRef.current.sessions) {
            stalePreloadsRef.current.sessions = false;
            loadSessionsQuery(
              sessionsQueryVariables(currentProjectId, condition),
              { fetchPolicy: "store-and-network" }
            );
          }
          return;
        }
        if (condition === "") {
          resolveSessionsSeed("", false);
        } else {
          setSessionsFilterSeed(null);
        }
      } else if (currentTabIndex === TAB_INDEX_MAP.config) {
        loadProjectConfigQuery({
          id: currentProjectId,
        });
      }
    }
  );
  useEffect(() => {
    startTransition(() => {
      loadTableQueryForTab(tabIndex, projectId as string);
    });
  }, [tabIndex, projectId]);

  const onTabChange = useCallback(
    (index: number) => {
      startTransition(() => {
        setCreationMode(null);
        const search = withSearchParams(
          clearSelectionScopedParams(location.search),
          (params) => {
            params.delete(CREATE_LLM_EVALUATOR_PARAM);
            params.delete(CREATE_CODE_EVALUATOR_PARAM);
          }
        );
        const tab = TAB_PATH_BY_INDEX[index] ?? "spans";
        navigate({
          pathname: `${rootPath}/${tab}`,
          search,
          hash: location.hash,
        });
      });
    },
    [location.hash, location.search, navigate, rootPath]
  );

  return (
    <main css={mainCSS}>
      <LegacyTraceFilterParamNotice
        isActive={tabIndex === TAB_INDEX_MAP.traces}
      />
      <TopNavActions order={1}>
        <ProjectTimeRangeControls project={data.project} />
      </TopNavActions>
      <ProjectPageQueryReferenceContext.Provider
        value={{
          spansQueryReference: spansQueryReference ?? null,
          spansFilterSeed,
          resolveSpansSeed,
          sessionsQueryReference: sessionsQueryReference ?? null,
          sessionsFilterSeed,
          resolveSessionsSeed,
          tracesQueryReference: tracesQueryReference ?? null,
          tracesFilterSeed,
          resolveTracesSeed,
          projectConfigQueryReference: projectConfigQueryReference ?? null,
        }}
      >
        <Tabs
          onSelectionChange={(key) => {
            if (typeof key === "string" && isTab(key)) {
              onTabChange(TAB_INDEX_MAP[key]);
            }
          }}
          selectedKey={tab}
        >
          <div css={tabBarRowCSS}>
            <TabList css={tabBarTabListCSS}>
              <Tab id="spans">Spans</Tab>
              <Tab id="traces">Traces</Tab>
              <Tab id="sessions">Sessions</Tab>
              <Tab id="metrics">Metrics</Tab>
              <Tab id="evaluators">Evaluators</Tab>
              <Tab id="config">Config</Tab>
            </TabList>
            {tab === "evaluators" ? (
              <div className="project-tab-bar__actions">
                <AddProjectEvaluatorMenu
                  size="S"
                  onSelectCreationMode={setCreationMode}
                />
              </div>
            ) : null}
          </div>
          <StreamingTabPanel id="spans" project={data.project} />
          <StreamingTabPanel id="traces" project={data.project} />
          <StreamingTabPanel id="sessions" project={data.project} />
          <LazyTabPanel padded={false} id="metrics">
            <Outlet />
          </LazyTabPanel>
          <LazyTabPanel padded={false} id="config">
            <Outlet />
          </LazyTabPanel>
          <LazyTabPanel padded={false} id="evaluators">
            <Outlet />
          </LazyTabPanel>
        </Tabs>
        {activeCreationMode ? (
          <CreateProjectEvaluatorSlideover
            isOpen
            onOpenChange={(isOpen) => {
              if (!isOpen) clearCreationMode();
            }}
            projectId={projectId}
            creationMode={activeCreationMode}
          />
        ) : null}
      </ProjectPageQueryReferenceContext.Provider>
    </main>
  );
}
