import { graphql } from "react-relay";

import { Icons } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import { summarizeSpanVolume } from "../usage/spanVolume";
import { SpanVolumeSparkChart } from "../usage/SpanVolumeSparkChart";
import type { SpansOverviewCardQuery } from "./__generated__/SpansOverviewCardQuery.graphql";
import type { RenderOverviewSummary } from "./OverviewCard";
import { OverviewCard } from "./OverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const spansOverviewCardGql = graphql`
  query SpansOverviewCardQuery(
    $timeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
  ) {
    spanCountTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {
      data {
        timestamp
        totalCount
      }
    }
  }
`;

type SpansOverviewCardProps = {
  queryRef: OverviewQueryRef<SpansOverviewCardQuery>;
  /** The number of days the query covers, today included. */
  numDays: number;
  /** The start of the first of those days. */
  startTime: Date;
};

function SpansSummary({
  queryRef,
  numDays,
  startTime,
  children,
}: SpansOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const data = useOverviewQuery<SpansOverviewCardQuery>({
    query: spansOverviewCardGql,
    queryRef,
  });
  const { dailySpans, numSpans } = summarizeSpanVolume({
    data: data.spanCountTimeSeries.data,
    currentStart: startTime,
  });
  return children({
    value: formatIntCompact(numSpans),
    qualifier: `${numDays} days`,
    chart:
      numSpans > 0 ? (
        <SpanVolumeSparkChart
          data={dailySpans}
          label={`Spans per day over the last ${numDays} days`}
        />
      ) : undefined,
  });
}

/**
 * The spans ingested over the last days, with a bar for each day.
 */
export function SpansOverviewCard(props: SpansOverviewCardProps) {
  return (
    <OverviewCard
      name="Spans"
      icon={<Icons.Span />}
      to="/settings/data"
      linkLabel="View"
      renderSummary={(render) => (
        <SpansSummary {...props}>{render}</SpansSummary>
      )}
    />
  );
}
