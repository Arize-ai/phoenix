import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Card, View } from "@phoenix/components";

import type { SpanVolumeCard_query$key } from "./__generated__/SpanVolumeCard_query.graphql";
import { summarizeSpanVolume } from "./spanVolume";
import { SpanVolumeChart } from "./SpanVolumeChart";

/**
 * The spans ingested per day over the time range, across all projects.
 */
export function SpanVolumeCard({
  query,
  numDays,
  currentStart,
}: {
  query: SpanVolumeCard_query$key;
  /** The number of days in the time range. */
  numDays: number;
  /** The start of the time range; earlier bins are left out. */
  currentStart: Date;
}) {
  const data = useFragment<SpanVolumeCard_query$key>(
    graphql`
      fragment SpanVolumeCard_query on Query
      @argumentDefinitions(
        timeRange: { type: "TimeRange!" }
        timeBinConfig: { type: "TimeBinConfig!" }
      ) {
        spanCountTimeSeries(
          timeRange: $timeRange
          timeBinConfig: $timeBinConfig
        ) {
          data {
            timestamp
            totalCount
          }
        }
      }
    `,
    query
  );
  const { dailySpans } = useMemo(
    () =>
      summarizeSpanVolume({
        data: data.spanCountTimeSeries.data,
        currentStart,
      }),
    [data.spanCountTimeSeries.data, currentStart]
  );
  return (
    <Card
      title="Span volume"
      subTitle={`Spans ingested per day in the last ${numDays} days`}
    >
      <View padding="size-200">
        <SpanVolumeChart data={dailySpans} />
      </View>
    </Card>
  );
}
