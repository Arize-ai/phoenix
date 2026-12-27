import { css } from "@emotion/react";
import { use } from "react";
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
  SegmentedControl,
  SegmentedControlItem,
  Text,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import { CanManageRetentionPolicy } from "@phoenix/components/auth";

import type { settingsDataPageLoaderQuery } from "./__generated__/settingsDataPageLoaderQuery.graphql";
import { NewRetentionPolicyDialog } from "./NewRetentionPolicyDialog";
import { RetentionPoliciesTable } from "./RetentionPoliciesTable";
import type { SettingsDataLoaderType } from "./settingsDataPageLoader";
import { settingsDataPageLoaderGql } from "./settingsDataPageLoader";
import { DatabaseTablesCard } from "./usage/DatabaseTablesCard";
import { SpanVolumeCard } from "./usage/SpanVolumeCard";
import { UsageByProjectCard } from "./usage/UsageByProjectCard";
import { UsageStats } from "./usage/UsageStats";
import {
  getUsageTimeRangeNumDays,
  isUsageTimeRangeKey,
  USAGE_TIME_RANGE_KEYS,
  USAGE_TIME_RANGE_SEARCH_PARAM,
} from "./usage/usageTimeRange";

const pageCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
`;

const usageHeaderCSS = css`
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--global-dimension-size-200);
`;

const usageStatsCSS = css`
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  overflow: hidden;
`;

const usageChartsCSS = css`
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: var(--global-dimension-size-200);

  & > * {
    flex: 1 1 var(--global-dimension-size-4000);
    min-width: 0;
  }

  & > :first-child {
    flex-grow: 2;
  }
`;

function SettingsDataUsage({
  query,
  loaderData,
}: {
  query: settingsDataPageLoaderQuery["response"];
  loaderData: SettingsDataLoaderType;
}) {
  const { timeRangeKey, timeRanges } = loaderData;
  const [, setSearchParams] = useSearchParams();
  const numDays = getUsageTimeRangeNumDays(timeRangeKey);
  return (
    <>
      <div css={usageHeaderCSS}>
        <Text color="text-700">Usage across all projects</Text>
        <SegmentedControl
          size="S"
          aria-label="Time range"
          selectedKey={timeRangeKey}
          onSelectionChange={(key) => {
            if (isUsageTimeRangeKey(key)) {
              setSearchParams(
                (searchParams) => {
                  searchParams.set(USAGE_TIME_RANGE_SEARCH_PARAM, key);
                  return searchParams;
                },
                { replace: true }
              );
            }
          }}
        >
          {USAGE_TIME_RANGE_KEYS.map((key) => (
            <SegmentedControlItem key={key} id={key}>
              {key}
            </SegmentedControlItem>
          ))}
        </SegmentedControl>
      </div>
      <div css={usageStatsCSS}>
        <UsageStats
          query={query}
          numDays={numDays}
          currentStart={timeRanges.current.start}
          hasPreviousPeriod
        />
      </div>
      <div css={usageChartsCSS}>
        <SpanVolumeCard
          query={query}
          numDays={numDays}
          currentStart={timeRanges.current.start}
        />
        <DatabaseTablesCard query={query} />
      </div>
      <UsageByProjectCard query={query} numDays={numDays} />
    </>
  );
}

export function SettingsDataPage() {
  const loaderData = useLoaderData<SettingsDataLoaderType>();
  invariant(loaderData, "loaderData is required");
  const { queryRef, canViewUsage } = use(loaderData.pageQuery);
  const data = usePreloadedQuery<settingsDataPageLoaderQuery>(
    settingsDataPageLoaderGql,
    queryRef
  );
  return (
    <div css={pageCSS}>
      {canViewUsage ? (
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
