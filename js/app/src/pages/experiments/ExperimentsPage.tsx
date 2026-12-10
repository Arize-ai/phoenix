import type { ReactNode } from "react";
import { Suspense } from "react";
import { graphql } from "react-relay";
import { Group, Panel } from "react-resizable-panels";
import { Outlet, useLoaderData } from "react-router";

import {
  Button,
  ErrorBoundary,
  Flex,
  Heading,
  Text,
  View,
} from "@phoenix/components";
import {
  ChartPanelStripSkeleton,
  METRIC_CHARTS_CONTENT_PANEL_ID,
  MetricChartsPanel,
  useMetricChartsLayout,
} from "@phoenix/components/chart";
import { TableSkeleton } from "@phoenix/components/table";
import { useOwnedPreloadedQuery } from "@phoenix/hooks";

import type { ExperimentsPageQuery } from "./__generated__/ExperimentsPageQuery.graphql";
import { ExperimentsEmpty } from "./ExperimentsEmpty";
import type { experimentsLoader } from "./experimentsLoader";
import {
  ExperimentsMetricsCharts,
  useAreExperimentsMetricChartsShown,
} from "./ExperimentsMetricsCharts";
import { ExperimentsTable } from "./ExperimentsTable";

export const ExperimentsPageQueryNode = graphql`
  query ExperimentsPageQuery(
    $datasetId: ID!
    $experimentFilterCondition: String
  ) {
    dataset: node(id: $datasetId) {
      id
      ... on Dataset {
        experimentCount
      }
      ...ExperimentsTableFragment
        @arguments(experimentFilterCondition: $experimentFilterCondition)
    }
  }
`;

export function ExperimentsPage() {
  const { queryRef, urlFilter } = useLoaderData<typeof experimentsLoader>();
  const data = useOwnedPreloadedQuery<ExperimentsPageQuery>({
    query: ExperimentsPageQueryNode,
    queryRef,
  });

  if (!data.dataset?.experimentCount) {
    return <ExperimentsEmpty />;
  }

  return (
    <>
      <ExperimentsMetricChartsPanelGroup
        experimentCount={data.dataset.experimentCount}
      >
        <ErrorBoundary fallback={ErrorBoundaryFallback}>
          <ExperimentsTable
            dataset={data.dataset}
            appliedFilterCondition={
              queryRef.variables.experimentFilterCondition ?? null
            }
            urlFilter={urlFilter}
          />
        </ErrorBoundary>
      </ExperimentsMetricChartsPanelGroup>
      <Suspense>
        <Outlet />
      </Suspense>
    </>
  );
}

/**
 * A loading placeholder for the experiments page: the metric charts strip,
 * when shown, above the table's toolbar and rows.
 */
export function ExperimentsPageSkeleton() {
  return (
    <ExperimentsMetricChartsPanelGroup isSkeleton>
      <TableSkeleton hasToolbar isSelectable rowCount="fill" />
    </ExperimentsMetricChartsPanelGroup>
  );
}

/**
 * Lays out the metric charts strip above the experiments table in a
 * vertically resizable panel group, the strip only while charts are shown.
 */
function ExperimentsMetricChartsPanelGroup({
  isSkeleton = false,
  experimentCount,
  children,
}: {
  /**
   * Show a skeleton of the charts in place of the charts, for a page that is
   * still loading.
   * @default false
   */
  isSkeleton?: boolean;
  /**
   * The dataset's experiment count. The charts remount when it changes, so a
   * deleted experiment leaves them.
   */
  experimentCount?: number | null;
  children: ReactNode;
}) {
  const areChartsShown = useAreExperimentsMetricChartsShown();
  const chartsLayout = useMetricChartsLayout({
    id: "experiments-table-metrics-layout",
    isChartsPanelShown: areChartsShown,
  });
  return (
    <Group orientation="vertical" {...chartsLayout}>
      {areChartsShown && (
        <MetricChartsPanel>
          {isSkeleton ? (
            <ChartPanelStripSkeleton />
          ) : (
            <ExperimentsMetricsCharts key={experimentCount} />
          )}
        </MetricChartsPanel>
      )}
      <Panel id={METRIC_CHARTS_CONTENT_PANEL_ID}>
        <View height="100%" overflow="hidden" flex="1 1 auto">
          {children}
        </View>
      </Panel>
    </Group>
  );
}
/**
 * Account for the issue in relay
 * @see https://github.com/facebook/relay/issues/4875
 */
function ErrorBoundaryFallback() {
  return (
    <View width="100%" height="100%">
      <Flex
        width="100%"
        height="100%"
        alignItems="center"
        justifyContent="center"
        direction="column"
      >
        <View width="400px">
          <Heading>Sorry about that!</Heading>
          <Text>
            There&apos;s a known issue in one of our dependencies that causes
            intermittent errors. We will resolve it as soon as there is an
            upstream fix.
            <br />
            <br />
            <Button variant="primary" onClick={() => window.location.reload()}>
              Refresh the page
            </Button>
          </Text>
        </View>
      </Flex>
    </View>
  );
}
