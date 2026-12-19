import { graphql, useFragment } from "react-relay";

import { Card, Text, View } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import type { RemovedByRetentionStatCard_query$key } from "./__generated__/RemovedByRetentionStatCard_query.graphql";
import { UsageStat } from "./UsageStat";

/**
 * The number of spans that retention policies deleted in the time range.
 */
export function RemovedByRetentionStatCard({
  query,
  numDays,
}: {
  query: RemovedByRetentionStatCard_query$key;
  /** The number of days in the time range. */
  numDays: number;
}) {
  const data = useFragment<RemovedByRetentionStatCard_query$key>(
    graphql`
      fragment RemovedByRetentionStatCard_query on Query
      @argumentDefinitions(timeRange: { type: "TimeRange!" }) {
        numSpansRemovedByRetention(timeRange: $timeRange)
      }
    `,
    query
  );
  return (
    <Card title="Removed by retention">
      <View padding="size-200">
        <UsageStat value={formatIntCompact(data.numSpansRemovedByRetention)}>
          <Text size="XS" color="text-700">
            {`Spans deleted by policies in the last ${numDays} days`}
          </Text>
        </UsageStat>
      </View>
    </Card>
  );
}
