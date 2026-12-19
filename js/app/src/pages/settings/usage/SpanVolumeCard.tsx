import { css } from "@emotion/react";
import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import {
  Card,
  SegmentedControl,
  SegmentedControlItem,
  Text,
  View,
} from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import type { SpanVolumeCard_query$key } from "./__generated__/SpanVolumeCard_query.graphql";
import { getSpanVolumeChangeText, summarizeSpanVolume } from "./spanVolume";
import { SpanVolumeChart } from "./SpanVolumeChart";
import type { UsageTimeRangeKey } from "./usageTimeRange";
import {
  getUsageTimeRangeNumDays,
  isUsageTimeRangeKey,
  USAGE_TIME_RANGE_KEYS,
} from "./usageTimeRange";

const summaryCSS = css`
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--global-dimension-size-150);
  margin-bottom: var(--global-dimension-size-200);
`;

/**
 * The number of spans the server received across all projects, per day, over
 * the selected time range.
 */
export function SpanVolumeCard({
  query,
  timeRangeKey,
  currentStart,
  onTimeRangeKeyChange,
}: {
  query: SpanVolumeCard_query$key;
  timeRangeKey: UsageTimeRangeKey;
  /** The start of the selected time range; earlier bins are the period before. */
  currentStart: Date;
  onTimeRangeKeyChange: (timeRangeKey: UsageTimeRangeKey) => void;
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
  const numDays = getUsageTimeRangeNumDays(timeRangeKey);
  const { dailySpans, numSpans, numSpansBefore } = useMemo(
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
      subTitle="Spans received across all projects"
      extra={
        <SegmentedControl
          size="S"
          aria-label="Time range"
          selectedKey={timeRangeKey}
          onSelectionChange={(key) => {
            if (isUsageTimeRangeKey(key)) {
              onTimeRangeKeyChange(key);
            }
          }}
        >
          {USAGE_TIME_RANGE_KEYS.map((key) => (
            <SegmentedControlItem key={key} id={key}>
              {key}
            </SegmentedControlItem>
          ))}
        </SegmentedControl>
      }
    >
      <View padding="size-200">
        <div css={summaryCSS}>
          <Text size="XL" fontFamily="mono">
            {formatIntCompact(numSpans)}
          </Text>
          <Text color="text-700">
            {`spans in the last ${numDays} days, ${getSpanVolumeChangeText({
              numSpans,
              numSpansBefore,
              numDays,
            })}`}
          </Text>
        </div>
        <SpanVolumeChart data={dailySpans} />
      </View>
    </Card>
  );
}
