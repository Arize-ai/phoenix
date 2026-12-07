import type { StoreApi } from "zustand";
import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";

import { PROJECT_STORAGE_KEY_PREFIX } from "@phoenix/constants/storageConstants";
import type {
  MetricChartTableView,
  ProjectMetricChartKey,
  ProjectTab,
} from "@phoenix/pages/project/constants";
import {
  DEFAULT_METRIC_CHART_KEYS,
  isProjectMetricChartKey,
  METRIC_CHART_TABLE_VIEWS,
} from "@phoenix/pages/project/constants";
import type { ResourceShareMetric } from "@phoenix/pages/project/metrics/resourceShare";
import { isResourceShareMetric } from "@phoenix/pages/project/metrics/resourceShare";

export interface ProjectState {
  projectId: string;
  defaultTab: ProjectTab;
  setDefaultTab: (tab: ProjectTab) => void;
  /**
   * Whether to show the aside panel on the spans and traces tables.
   * @default true
   */
  showTableAside: boolean;
  /**
   * Set whether to show the aside panel on the spans and traces tables.
   */
  setShowTableAside: (showTableAside: boolean) => void;
  /**
   * Whether the tables offer metric charts above them.
   * @default true
   */
  showMetricCharts: boolean;
  /**
   * The metric charts to show above each project table view.
   */
  metricChartKeys: Record<MetricChartTableView, ProjectMetricChartKey[]>;
  /**
   * Set the metric charts to show above a project table view.
   */
  setMetricChartKeys: (
    view: MetricChartTableView,
    keys: ProjectMetricChartKey[]
  ) => void;
  /**
   * What the evaluator share chart measures.
   */
  evaluatorShareMetric: ResourceShareMetric;
  setEvaluatorShareMetric: (metric: ResourceShareMetric) => void;
}

export interface ProjectStore {
  state: StoreApi<ProjectState>;
}

const makeProjectStoreKey = (projectId: string) =>
  `${PROJECT_STORAGE_KEY_PREFIX}${projectId}`;

export type CreateProjectStoreProps = {
  projectId: string;
  /** Isolates persisted preferences for an embedded surface. */
  scope?: string;
  showTableAside?: boolean;
  showMetricCharts?: boolean;
};

export function createProjectStore({
  projectId,
  scope,
  showTableAside = true,
  showMetricCharts = true,
}: CreateProjectStoreProps): ProjectStore {
  const state = create<ProjectState>()(
    persist(
      devtools((set) => ({
        projectId,
        defaultTab: "spans",
        setDefaultTab: (tab: ProjectTab) => {
          set({ defaultTab: tab }, false, { type: "setDefaultTab" });
        },
        showTableAside,
        setShowTableAside: (showTableAside: boolean) => {
          set({ showTableAside }, false, {
            type: "setShowTableAside",
          });
        },
        showMetricCharts,
        metricChartKeys: DEFAULT_METRIC_CHART_KEYS,
        setMetricChartKeys: (
          view: MetricChartTableView,
          keys: ProjectMetricChartKey[]
        ) => {
          set(
            (state) => ({
              metricChartKeys: { ...state.metricChartKeys, [view]: keys },
            }),
            false,
            { type: "setMetricChartKeys" }
          );
        },
        evaluatorShareMetric: "cost",
        setEvaluatorShareMetric: (
          evaluatorShareMetric: ResourceShareMetric
        ) => {
          set({ evaluatorShareMetric }, false, {
            type: "setEvaluatorShareMetric",
          });
        },
      })),
      {
        name: `${makeProjectStoreKey(projectId)}${scope ? `-${scope}` : ""}`,
        // The mounting surface owns this layout choice; do not persist it.
        partialize: ({
          defaultTab,
          showTableAside,
          metricChartKeys,
          evaluatorShareMetric,
        }) => ({
          defaultTab,
          showTableAside,
          metricChartKeys,
          evaluatorShareMetric,
        }),
        merge: (persistedState, currentState) => {
          const merged = {
            ...currentState,
            ...(persistedState as Partial<ProjectState>),
          };
          // Persisted chart keys may reference charts that no longer exist in
          // the chart catalog; drop them so stale keys don't render as empty
          // panels
          const metricChartKeys = { ...DEFAULT_METRIC_CHART_KEYS };
          for (const view of METRIC_CHART_TABLE_VIEWS) {
            const keys = merged.metricChartKeys?.[view];
            if (Array.isArray(keys)) {
              metricChartKeys[view] = keys.filter(isProjectMetricChartKey);
            }
          }
          merged.metricChartKeys = metricChartKeys;
          if (!isResourceShareMetric(merged.evaluatorShareMetric)) {
            merged.evaluatorShareMetric = currentState.evaluatorShareMetric;
          }
          return merged;
        },
      }
    )
  );

  return { state };
}
