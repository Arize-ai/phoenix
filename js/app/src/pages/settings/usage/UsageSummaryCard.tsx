import { css } from "@emotion/react";
import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import { Card, Flex, Link, Text, View } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import type { UsageSummaryCard_query$key } from "./__generated__/UsageSummaryCard_query.graphql";
import { sumTableBytes } from "./databaseSize";
import { DatabaseUsage } from "./DatabaseUsage";
import { getSpanVolumeChangeText, summarizeSpanVolume } from "./spanVolume";
import { SpanVolumeSparkChart } from "./SpanVolumeSparkChart";
import { UsageStat } from "./UsageStat";

const figuresCSS = css`
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--global-dimension-size-300);
  padding: var(--global-dimension-size-200);
  flex: 1 1 auto;
`;

/**
 * A summary of the database's size and the spans received over the last
 * `numDays` days, linking to the Usage & Retention settings.
 */
export function UsageSummaryCard({
  query,
  numDays,
  currentStart,
}: {
  query: UsageSummaryCard_query$key;
  numDays: number;
  /** The start of the summarized period; earlier bins are the period before. */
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
  const { dailySpans, numSpans, numSpansBefore } = useMemo(
    () =>
      summarizeSpanVolume({
        data: data.spanCountTimeSeries.data,
        currentStart,
      }),
    [data.spanCountTimeSeries.data, currentStart]
  );
  const changeText = getSpanVolumeChangeText({
    numSpans,
    numSpansBefore,
    numDays,
  });
  return (
    <Card title="Usage" subTitle={`Last ${numDays} days`}>
      <div css={figuresCSS}>
        <DatabaseUsage
          label="Database"
          usedBytes={sumTableBytes(data.dbTableStats)}
          capacityBytes={data.dbStorageCapacityBytes ?? null}
        />
        <UsageStat label="Spans" value={formatIntCompact(numSpans)}>
          <SpanVolumeSparkChart
            data={dailySpans}
            label={`Spans per day over the last ${numDays} days`}
          />
          <Text size="XS" color="text-700">
            {changeText.charAt(0).toUpperCase() + changeText.slice(1)}
          </Text>
        </UsageStat>
      </div>
      <View
        paddingX="size-200"
        paddingY="size-100"
        borderTopWidth="thin"
        borderColor="default"
      >
        <Flex direction="row" justifyContent="end">
          <Link to="/settings/data">View usage & retention</Link>
        </Flex>
      </View>
    </Card>
  );
}
