import { css } from "@emotion/react";
import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Card, Link, TextSkeleton } from "@phoenix/components";

import type { UsageSummaryCard_query$key } from "./__generated__/UsageSummaryCard_query.graphql";
import { sumTableBytes } from "./databaseSize";
import { isProjectRetainedForever } from "./projectUsage";
import { summarizeSpanVolume } from "./spanVolume";
import { UsageOverview, UsageOverviewSkeleton } from "./UsageOverview";

const USAGE_AND_RETENTION_PATH = "/settings/data";

const usageSummaryCardSkeletonCSS = css`
  .usage-summary-card-skeleton__header {
    display: flex;
    align-items: center;
    height: var(--global-card-header-height);
    padding: 0 var(--global-dimension-size-200);
  }
`;

function UsageSummaryCardLink() {
  return <Link to={USAGE_AND_RETENTION_PATH}>View usage & retention</Link>;
}

/**
 * A summary of the database's size, the spans ingested over the last
 * `numDays` days and the projects that keep their traces forever, linking to
 * the Usage & Retention settings.
 */
export function UsageSummaryCard({
  query,
  numDays,
  currentStart,
}: {
  query: UsageSummaryCard_query$key;
  numDays: number;
  /** The start of the summarized period; earlier bins are left out. */
  currentStart: Date;
}) {
  const data = useFragment<UsageSummaryCard_query$key>(
    graphql`
      fragment UsageSummaryCard_query on Query
      @argumentDefinitions(
        timeRange: { type: "TimeRange!" }
        timeBinConfig: { type: "TimeBinConfig!" }
      ) {
        dbTableStats {
          numBytes
        }
        dbStorageCapacityBytes
        spanCountTimeSeries(
          timeRange: $timeRange
          timeBinConfig: $timeBinConfig
        ) {
          data {
            timestamp
            totalCount
          }
        }
        projects(
          first: 1000
          sort: { col: endTime, dir: desc }
          filter: { kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR] }
        ) {
          pageInfo {
            hasNextPage
          }
          edges {
            node {
              id
              traceRetentionPolicy {
                id
                name
                rule {
                  __typename
                  ... on TraceRetentionRuleMaxCount {
                    maxCount
                  }
                  ... on TraceRetentionRuleMaxDays {
                    maxDays
                  }
                  ... on TraceRetentionRuleMaxDaysOrCount {
                    maxDays
                    maxCount
                  }
                }
              }
            }
          }
        }
      }
    `,
    query
  );
  const { dailySpans, numSpans } = useMemo(
    () =>
      summarizeSpanVolume({
        data: data.spanCountTimeSeries.data,
        currentStart,
      }),
    [data.spanCountTimeSeries.data, currentStart]
  );
  const numProjectsRetainedForever = data.projects.edges.filter(({ node }) =>
    isProjectRetainedForever({
      policyName: node.traceRetentionPolicy.name,
      rule: node.traceRetentionPolicy.rule,
    })
  ).length;
  return (
    <Card title="Usage" extra={<UsageSummaryCardLink />}>
      <UsageOverview
        dailySpans={dailySpans}
        numSpans={numSpans}
        numDays={numDays}
        usedBytes={sumTableBytes(data.dbTableStats)}
        capacityBytes={data.dbStorageCapacityBytes ?? null}
        numProjectsRetainedForever={numProjectsRetainedForever}
        numProjects={data.projects.edges.length}
        isCountingSomeProjects={data.projects.pageInfo.hasNextPage}
        policiesHref={USAGE_AND_RETENTION_PATH}
      />
    </Card>
  );
}

/**
 * {@link UsageSummaryCard} while it loads: the header of the card above its
 * figures, without the card's frame.
 */
export function UsageSummaryCardSkeleton() {
  return (
    <div css={usageSummaryCardSkeletonCSS}>
      <div className="usage-summary-card-skeleton__header" aria-hidden>
        <TextSkeleton size="M" width="var(--global-dimension-size-1200)" />
      </div>
      <UsageOverviewSkeleton />
    </div>
  );
}
