import { graphql, loadQuery } from "react-relay";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { settingsGeneralPageLoaderQuery } from "./__generated__/settingsGeneralPageLoaderQuery.graphql";
import { fetchCanViewUsage } from "./usage/fetchCanViewUsage";
import {
  getUsageQueryVariables,
  getUsageTimeRanges,
} from "./usage/usageTimeRange";

/**
 * The number of days the General tab's usage summary covers.
 */
export const GENERAL_USAGE_NUM_DAYS = 30;

export const settingsGeneralPageLoaderGQL = graphql`
  query settingsGeneralPageLoaderQuery(
    $spanCountTimeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
  ) {
    ...UsageSummaryCard_query
      @arguments(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig)
  }
`;

/**
 * Loads the usage summary for viewers who may read usage. Other viewers get a
 * null query reference and no usage request.
 */
export async function settingsGeneralPageLoader() {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { spanCountTimeRange, timeBinConfig } = getUsageQueryVariables({
    timeRanges,
  });
  const canViewUsage = await fetchCanViewUsage();
  const queryRef = canViewUsage
    ? loadQuery<settingsGeneralPageLoaderQuery>(
        RelayEnvironment,
        settingsGeneralPageLoaderGQL,
        { spanCountTimeRange, timeBinConfig }
      )
    : null;
  return { queryRef, timeRanges };
}

export type settingsGeneralPageLoaderType = Awaited<
  ReturnType<typeof settingsGeneralPageLoader>
>;
