import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Text } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";
import {
  createPolicyRuleSummaryText,
  isRetentionRuleInfinite,
} from "@phoenix/utils/retentionPolicyUtils";

import type { UsageStats_query$key } from "./__generated__/UsageStats_query.graphql";
import { isDatabaseUsageHigh, sumTableBytes } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { DefaultRetentionStat } from "./DefaultRetentionStat";
import { getSpanVolumeChangeText, summarizeSpanVolume } from "./spanVolume";
import { UsageStat } from "./UsageStat";
import { UsageStatGroup } from "./UsageStatGroup";

/**
 * The headline usage figures: the space the database uses, the spans
 * ingested in the time range, and the default retention policy.
 */
export function UsageStats({
  query,
  numDays,
  currentStart,
}: {
  query: UsageStats_query$key;
  /** The number of days in the time range. */
  numDays: number;
  /** The start of the time range; earlier bins count as the period before. */
  currentStart: Date;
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
  const { numSpans, numSpansBefore } = useMemo(
    () =>
      summarizeSpanVolume({
        data: data.spanCountTimeSeries.data,
        currentStart,
      }),
    [data.spanCountTimeSeries.data, currentStart]
  );
  const usedBytes = sumTableBytes(data.dbTableStats);
  const capacityBytes = data.dbStorageCapacityBytes ?? null;
  const defaultPolicy = data.defaultProjectTraceRetentionPolicy;
  return (
    <UsageStatGroup>
      <DatabaseUsage usedBytes={usedBytes} capacityBytes={capacityBytes} />
      <UsageStat label="Spans ingested" value={formatIntCompact(numSpans)}>
        <Text size="XS" color="text-700">
          {`Last ${numDays} days, ${getSpanVolumeChangeText({
            numSpans,
            numSpansBefore,
            numDays,
          })}`}
        </Text>
      </UsageStat>
      <DefaultRetentionStat
        ruleText={createPolicyRuleSummaryText(defaultPolicy.rule)}
        numProjects={defaultPolicy.projects.edges.length}
        hasMoreProjects={defaultPolicy.projects.pageInfo.hasNextPage}
        isWarning={
          isRetentionRuleInfinite(defaultPolicy.rule) &&
          isDatabaseUsageHigh({ usedBytes, capacityBytes })
        }
      />
    </UsageStatGroup>
  );
}
