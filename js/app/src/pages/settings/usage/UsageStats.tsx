import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Text } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import type { UsageStats_query$key } from "./__generated__/UsageStats_query.graphql";
import { isDatabaseUsageHigh, sumTableBytes } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { KeptForeverStat } from "./KeptForeverStat";
import { isProjectRetainedForever } from "./projectUsage";
import { getSpanVolumeChangeText, summarizeSpanVolume } from "./spanVolume";
import { UsageStat } from "./UsageStat";
import { UsageStatGroup } from "./UsageStatGroup";

/**
 * The headline usage figures: the space the database uses, the spans
 * ingested and removed by retention in the time range, and the projects that
 * keep their traces forever.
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
        timeRange: { type: "TimeRange!" }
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
        numSpansRemovedByRetention(timeRange: $timeRange)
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
  const numProjectsRetainedForever = data.projects.edges.filter(({ node }) =>
    isProjectRetainedForever({
      policyName: node.traceRetentionPolicy.name,
      rule: node.traceRetentionPolicy.rule,
    })
  ).length;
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
      <UsageStat
        label="Removed by retention"
        value={formatIntCompact(data.numSpansRemovedByRetention)}
      >
        <Text size="XS" color="text-700">
          {`Spans deleted by policies in the last ${numDays} days`}
        </Text>
      </UsageStat>
      <KeptForeverStat
        numProjectsRetainedForever={numProjectsRetainedForever}
        numProjects={data.projects.edges.length}
        isCountingSomeProjects={data.projects.pageInfo.hasNextPage}
        isDatabaseUsageHigh={isDatabaseUsageHigh({ usedBytes, capacityBytes })}
      />
    </UsageStatGroup>
  );
}
