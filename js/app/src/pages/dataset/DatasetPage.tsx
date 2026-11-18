import { css } from "@emotion/react";
import { Suspense, useCallback, useMemo } from "react";
import { graphql, usePreloadedQuery } from "react-relay";
import {
  Outlet,
  useLoaderData,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router";
import invariant from "tiny-invariant";

import { useAdvertiseAgentContext } from "@phoenix/agent/context/useAdvertiseAgentContext";
import {
  Counter,
  Flex,
  Heading,
  LazyTabPanel,
  Loading,
  PageHeader,
  Tab,
  TabList,
  Tabs,
  ToggleButton,
  Token,
} from "@phoenix/components";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { DatasetLabelConfigButton } from "@phoenix/components/dataset";
import { TableSkeleton } from "@phoenix/components/table";
import { DatasetProvider } from "@phoenix/contexts/DatasetContext";
import type { datasetLoader } from "@phoenix/pages/dataset/datasetLoader";
import { DatasetMetricsPageSkeleton } from "@phoenix/pages/dataset/metrics/DatasetMetricsPage";
import { ExperimentsEmpty } from "@phoenix/pages/experiments/ExperimentsEmpty";
import { ExperimentsPageSkeleton } from "@phoenix/pages/experiments/ExperimentsPage";

import type {
  DatasetPageQuery,
  DatasetPageQuery$data,
} from "./__generated__/DatasetPageQuery.graphql";
import { DatasetDownloadMenu } from "./DatasetDownloadMenu";
import { RunDatasetExperimentButton } from "./RunDatasetExperimentButton";
import {
  DATASET_VERSIONS_OPEN_VALUE,
  DATASET_VERSIONS_SEARCH_PARAM,
  DatasetVersionsDrawer,
  getIsDatasetVersionsOpen,
} from "./versions";

export const DatasetPageQueryNode = graphql`
  query DatasetPageQuery($id: ID!) {
    dataset: node(id: $id) {
      id
      ... on Dataset {
        id
        name
        description
        exampleCount
        experimentCount
        evaluatorCount
        labels {
          id
          name
          color
        }
        latestVersions: versions(
          first: 1
          sort: { col: createdAt, dir: desc }
        ) {
          edges {
            version: node {
              id
              description
              createdAt
            }
          }
        }
      }
    }
  }
`;

export function DatasetPage() {
  const loaderData = useLoaderData<typeof datasetLoader>();
  invariant(loaderData, "loaderData is required");
  const data = usePreloadedQuery<DatasetPageQuery>(
    DatasetPageQueryNode,
    loaderData.queryRef
  );

  const latestVersion = useMemo(() => {
    const versions = data.dataset.latestVersions;
    if (versions?.edges && versions.edges.length) {
      return versions.edges[0].version;
    }
    return null;
  }, [data]);

  return (
    <DatasetProvider
      // Keyed so a change of dataset remounts everything below with fresh
      // dataset state, including any edit session on the examples tab.
      key={data.dataset.id}
      datasetId={data.dataset.id}
      datasetName={data.dataset.name as string}
      latestVersion={latestVersion}
    >
      <Suspense fallback={<Loading />}>
        <DatasetPageContent dataset={data.dataset} />
      </Suspense>
    </DatasetProvider>
  );
}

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
    div[role="tablist"] {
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

const TABS_CONFIG = {
  0: "experiments",
  1: "examples",
  2: "evaluators",
  3: "metrics",
} as const;

const TABS_LIST = Object.values(TABS_CONFIG);

type TabName = (typeof TABS_LIST)[number];

function isTabName(name: unknown): name is TabName {
  return typeof name === "string" && (TABS_LIST as string[]).includes(name);
}

function getTabIndexFromPathname(pathname: string): number {
  // Check all path segments for a valid tab name
  // This handles nested routes like /datasets/:id/examples/:exampleId
  const segments = pathname.split("/");
  for (const segment of segments) {
    if (isTabName(segment)) {
      return TABS_LIST.indexOf(segment);
    }
  }
  return 0;
}

function DatasetPageContent({
  dataset,
}: {
  dataset: DatasetPageQuery$data["dataset"];
}) {
  const datasetId = dataset.id;
  // The experiments and metrics tabs render ExperimentsEmpty once loaded when
  // there are no experiments, so their fallbacks show it too rather than a
  // skeleton of charts and a table that will never appear.
  const hasExperiments = Boolean(dataset.experimentCount);
  const latestVersionId = useMemo(() => {
    const versions = dataset.latestVersions;
    if (versions?.edges && versions.edges.length > 0) {
      return versions.edges[0].version.id ?? null;
    }
    return null;
  }, [dataset]);
  const advertisedDatasetContext = useMemo(
    () => ({
      type: "dataset" as const,
      datasetNodeId: datasetId,
      datasetVersionNodeId: latestVersionId,
    }),
    [datasetId, latestVersionId]
  );
  useAdvertiseAgentContext(advertisedDatasetContext);

  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const isVersionsOpen = getIsDatasetVersionsOpen(searchParams);
  const onTabChange = useCallback(
    (tabIndex: number) => {
      if (TABS_CONFIG[tabIndex as keyof typeof TABS_CONFIG]) {
        const path = TABS_CONFIG[tabIndex as keyof typeof TABS_CONFIG];
        // Other params belong to the tab being left, so only the versions
        // drawer carries over
        const search = isVersionsOpen
          ? `?${new URLSearchParams({ [DATASET_VERSIONS_SEARCH_PARAM]: DATASET_VERSIONS_OPEN_VALUE })}`
          : "";
        navigate(`/datasets/${datasetId}/${path}${search}`);
      }
    },
    [navigate, datasetId, isVersionsOpen]
  );
  const setIsVersionsOpen = useCallback(
    (isOpen: boolean) => {
      setSearchParams((params) => {
        if (isOpen) {
          params.set(
            DATASET_VERSIONS_SEARCH_PARAM,
            DATASET_VERSIONS_OPEN_VALUE
          );
        } else {
          params.delete(DATASET_VERSIONS_SEARCH_PARAM);
        }
        return params;
      });
    },
    [setSearchParams]
  );

  // Set the initial tab
  const location = useLocation();
  const initialIndex = getTabIndexFromPathname(location.pathname);
  return (
    <main css={mainCSS}>
      <PageHeader
        title={
          <Flex direction="row" gap="size-100" alignItems="center">
            <Heading level={1}>{dataset.name}</Heading>
            {dataset.labels && dataset.labels.length > 0 && (
              <ul
                css={css`
                  display: flex;
                  flex-direction: row;
                  gap: var(--global-dimension-size-100);
                  min-width: 0;
                  flex-wrap: wrap;
                `}
              >
                {dataset.labels.map((label) => (
                  <li key={label.id}>
                    <Token color={label.color}>
                      <Truncate maxWidth={200} title={label.name}>
                        {label.name}
                      </Truncate>
                    </Token>
                  </li>
                ))}
              </ul>
            )}
          </Flex>
        }
        subTitle={dataset.description || "--"}
        extra={
          <Flex direction="row" gap="size-100" alignItems="center">
            <DatasetDownloadMenu datasetId={dataset.id} />
            <DatasetLabelConfigButton datasetId={dataset.id} />
            <RunDatasetExperimentButton variant="primary" size="M" />
          </Flex>
        }
      />
      <Tabs
        selectedKey={TABS_LIST[initialIndex]}
        onSelectionChange={(key) => {
          if (isTabName(key)) {
            onTabChange(TABS_LIST.indexOf(key));
          }
        }}
      >
        <TabList
          extra={
            <ToggleButton
              size="S"
              isSelected={isVersionsOpen}
              onChange={setIsVersionsOpen}
            >
              Versions
            </ToggleButton>
          }
        >
          <Tab id="experiments">
            Experiments{" "}
            <Counter variant="quiet" count={dataset.experimentCount ?? null} />
          </Tab>
          <Tab id="examples">
            Examples{" "}
            <Counter variant="quiet" count={dataset.exampleCount ?? null} />
          </Tab>
          <Tab id="evaluators">
            Evaluators{" "}
            <Counter variant="quiet" count={dataset.evaluatorCount ?? null} />
          </Tab>
          <Tab id="metrics">Metrics</Tab>
        </TabList>
        <LazyTabPanel id="experiments">
          <Suspense
            fallback={
              hasExperiments ? (
                <ExperimentsPageSkeleton />
              ) : (
                <ExperimentsEmpty />
              )
            }
          >
            <Outlet />
          </Suspense>
        </LazyTabPanel>
        <LazyTabPanel id="examples">
          <Suspense
            fallback={<TableSkeleton hasToolbar isSelectable rowCount="fill" />}
          >
            <Outlet />
          </Suspense>
        </LazyTabPanel>
        <LazyTabPanel id="evaluators">
          <Suspense fallback={<TableSkeleton hasToolbar rowCount="fill" />}>
            <Outlet />
          </Suspense>
        </LazyTabPanel>
        <LazyTabPanel id="metrics">
          <Suspense
            fallback={
              hasExperiments ? (
                <DatasetMetricsPageSkeleton />
              ) : (
                <ExperimentsEmpty />
              )
            }
          >
            <Outlet />
          </Suspense>
        </LazyTabPanel>
      </Tabs>
      {isVersionsOpen ? (
        <DatasetVersionsDrawer
          datasetId={datasetId}
          onClose={() => setIsVersionsOpen(false)}
        />
      ) : null}
    </main>
  );
}
