import { css } from "@emotion/react";
import { usePreloadedQuery } from "react-relay";
import { Outlet, useLoaderData, useSearchParams } from "react-router";
import invariant from "tiny-invariant";

import {
  Button,
  Card,
  DialogTrigger,
  DocumentationHelp,
  Icon,
  Icons,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import { CanManageRetentionPolicy } from "@phoenix/components/auth";

import type { settingsDataPageLoaderQuery } from "./__generated__/settingsDataPageLoaderQuery.graphql";
import { NewRetentionPolicyDialog } from "./NewRetentionPolicyDialog";
import { RetentionPoliciesTable } from "./RetentionPoliciesTable";
import type { SettingsDataLoaderType } from "./settingsDataPageLoader";
import { settingsDataPageLoaderGql } from "./settingsDataPageLoader";
import { DatabaseStatCard } from "./usage/DatabaseStatCard";
import { DatabaseTablesCard } from "./usage/DatabaseTablesCard";
import { ProjectsStatCard } from "./usage/ProjectsStatCard";
import { RemovedByRetentionStatCard } from "./usage/RemovedByRetentionStatCard";
import { SpanVolumeCard } from "./usage/SpanVolumeCard";
import { UsageByProjectCard } from "./usage/UsageByProjectCard";
import {
  getUsageTimeRangeNumDays,
  USAGE_TIME_RANGE_SEARCH_PARAM,
} from "./usage/usageTimeRange";

const pageCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
`;

const statCardsCSS = css`
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--global-dimension-size-200);
  @media (max-width: 900px) {
    grid-template-columns: minmax(0, 1fr);
  }
`;

function SettingsDataUsage({
  query,
  loaderData,
}: {
  query: settingsDataPageLoaderQuery["response"];
  loaderData: SettingsDataLoaderType;
}) {
  const { timeRangeKey, timeRanges, activeSince } = loaderData;
  const [, setSearchParams] = useSearchParams();
  const numDays = getUsageTimeRangeNumDays(timeRangeKey);
  return (
    <>
      <SpanVolumeCard
        query={query}
        timeRangeKey={timeRangeKey}
        currentStart={timeRanges.current.start}
        onTimeRangeKeyChange={(key) => {
          setSearchParams(
            (searchParams) => {
              searchParams.set(USAGE_TIME_RANGE_SEARCH_PARAM, key);
              return searchParams;
            },
            { replace: true }
          );
        }}
      />
      <div css={statCardsCSS}>
        <ProjectsStatCard query={query} activeSince={activeSince} />
        <DatabaseStatCard query={query} />
        <RemovedByRetentionStatCard query={query} numDays={numDays} />
      </div>
      <UsageByProjectCard query={query} numDays={numDays} />
      <DatabaseTablesCard query={query} />
    </>
  );
}

export function SettingsDataPage() {
  const loaderData = useLoaderData<SettingsDataLoaderType>();
  invariant(loaderData, "loaderData is required");
  const data = usePreloadedQuery<settingsDataPageLoaderQuery>(
    settingsDataPageLoaderGql,
    loaderData.queryRef
  );
  return (
    <div css={pageCSS}>
      {loaderData.canViewUsage ? (
        <SettingsDataUsage query={data} loaderData={loaderData} />
      ) : null}
      <Card
        title="Retention Policies"
        titleExtra={
          <DocumentationHelp topic="dataRetention">
            Automatically purge project traces by age or trace count on a
            configurable schedule.
          </DocumentationHelp>
        }
        extra={
          <CanManageRetentionPolicy>
            <DialogTrigger>
              <Button
                size="S"
                variant="primary"
                leadingVisual={<Icon svg={<Icons.Plus />} />}
              >
                New Policy
              </Button>
              <ViewportModalOverlay>
                <ViewportModal>
                  <NewRetentionPolicyDialog />
                </ViewportModal>
              </ViewportModalOverlay>
            </DialogTrigger>
          </CanManageRetentionPolicy>
        }
      >
        <RetentionPoliciesTable query={data} />
      </Card>
      <Outlet />
    </div>
  );
}
