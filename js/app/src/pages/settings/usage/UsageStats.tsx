import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import {
  createPolicyRuleSummaryText,
  isRetentionRuleInfinite,
} from "@phoenix/utils/retentionPolicyUtils";

import type { UsageStats_query$key } from "./__generated__/UsageStats_query.graphql";
import { sumTableBytes } from "./databaseSize";
import { summarizeSpanVolume } from "./spanVolume";
import { UsageOverview } from "./UsageOverview";

/**
 * The headline usage figures: the space the database uses, the spans
 * ingested in the time range, and the default retention policy.
 */
export function UsageStats({
  query,
  numDays,
  currentStart,
  hasPreviousPeriod = false,
  policiesHref,
}: {
  query: UsageStats_query$key;
  /** The number of days in the time range. */
  numDays: number;
  /** The start of the time range; earlier bins count as the period before. */
  currentStart: Date;
  /**
   * Whether the span count series also covers the period before the time
   * range, to compare the two.
   */
  hasPreviousPeriod?: boolean;
  /** Where to manage retention policies. */
  policiesHref?: string;
}) {
  const data = useFragment<UsageStats_query$key>(
    graphql`
      fragment UsageStats_query on Query
      @argumentDefinitions(
        spanCountTimeRange: { type: "TimeRange!" }
        timeBinConfig: { type: "TimeBinConfig!" }
      ) {
        dbTableStats {
          numBytes
        }
        dbStorageCapacityBytes
        spanCountTimeSeries(
          timeRange: $spanCountTimeRange
          timeBinConfig: $timeBinConfig
        ) {
          data {
            timestamp
            totalCount
          }
        }
        defaultProjectTraceRetentionPolicy {
          id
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
          projects(first: 1000) {
            pageInfo {
              hasNextPage
            }
            edges {
              node {
                id
              }
            }
          }
        }
      }
    `,
    query
  );
  const { dailySpans, numSpans, numSpansBefore } = useMemo(
    () =>
      summarizeSpanVolume({
        data: data.spanCountTimeSeries.data,
        currentStart,
      }),
    [data.spanCountTimeSeries.data, currentStart]
  );
  const defaultPolicy = data.defaultProjectTraceRetentionPolicy;
  return (
    <UsageOverview
      dailySpans={dailySpans}
      numSpans={numSpans}
      numSpansBefore={hasPreviousPeriod ? numSpansBefore : undefined}
      numDays={numDays}
      usedBytes={sumTableBytes(data.dbTableStats)}
      capacityBytes={data.dbStorageCapacityBytes ?? null}
      defaultRetentionRuleText={createPolicyRuleSummaryText(defaultPolicy.rule)}
      isDefaultRetentionInfinite={isRetentionRuleInfinite(defaultPolicy.rule)}
      numDefaultRetentionProjects={defaultPolicy.projects.edges.length}
      hasMoreDefaultRetentionProjects={
        defaultPolicy.projects.pageInfo.hasNextPage
      }
      policiesHref={policiesHref}
    />
  );
}
