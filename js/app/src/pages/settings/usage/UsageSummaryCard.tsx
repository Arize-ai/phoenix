import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Card, Link } from "@phoenix/components";

import type { UsageSummaryCard_query$key } from "./__generated__/UsageSummaryCard_query.graphql";
import { sumTableBytes } from "./databaseSize";
import { summarizeSpanVolume } from "./spanVolume";
import { UsageOverview, UsageOverviewSkeleton } from "./UsageOverview";

function UsageSummaryCardLink() {
  return <Link to="/settings/data">View usage & retention</Link>;
}

/**
 * A summary of the spans received over the last `numDays` days and the
 * database's size, linking to the Usage & Retention settings.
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
  return (
    <Card
      title="Usage"
      subTitle={`Last ${numDays} days`}
      extra={<UsageSummaryCardLink />}
    >
      <UsageOverview
        dailySpans={dailySpans}
        numSpans={numSpans}
        numDays={numDays}
        usedBytes={sumTableBytes(data.dbTableStats)}
        capacityBytes={data.dbStorageCapacityBytes ?? null}
      />
    </Card>
  );
}

/**
 * {@link UsageSummaryCard} while its figures load, at the loaded card's size.
 */
export function UsageSummaryCardSkeleton({ numDays }: { numDays: number }) {
  return (
    <Card
      title="Usage"
      subTitle={`Last ${numDays} days`}
      extra={<UsageSummaryCardLink />}
    >
      <UsageOverviewSkeleton />
    </Card>
  );
}
