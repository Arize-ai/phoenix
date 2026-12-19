import { graphql, loadQuery } from "react-relay";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { settingsGeneralPageLoaderQuery } from "./__generated__/settingsGeneralPageLoaderQuery.graphql";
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

export function settingsGeneralPageLoader() {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { spanCountTimeRange, timeBinConfig } = getUsageQueryVariables({
    timeRanges,
  });
  const queryRef = loadQuery<settingsGeneralPageLoaderQuery>(
    RelayEnvironment,
    settingsGeneralPageLoaderGQL,
    { spanCountTimeRange, timeBinConfig }
  );
  return { queryRef, timeRanges };
}

export type settingsGeneralPageLoaderType = ReturnType<
  typeof settingsGeneralPageLoader
>;
