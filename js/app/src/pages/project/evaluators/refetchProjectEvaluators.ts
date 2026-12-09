import type { Environment } from "react-relay";
import { fetchQuery, graphql } from "react-relay";

import type { OpenTimeRangeWithKey } from "@phoenix/components/datetime";
import { getUTCOffsetMinutes } from "@phoenix/hooks/useUTCOffsetMinutes";
import type { refetchProjectEvaluatorsQuery } from "@phoenix/pages/project/evaluators/__generated__/refetchProjectEvaluatorsQuery.graphql";
import { getEvaluatorScoreWindow } from "@phoenix/pages/project/evaluators/projectEvaluatorScoreWindow";
import { getStoredIncludeMeanScore } from "@phoenix/pages/project/evaluators/projectEvaluatorsLoader";

const PAGE_SIZE = 30;

const query = graphql`
  query refetchProjectEvaluatorsQuery(
    $projectId: ID!
    $first: Int!
    $filter: ProjectEvaluatorFilter
    $timeRange: TimeRange!
    $scoreTimeRange: TimeRange!
    $scorePreviousTimeRange: TimeRange!
    $scoreTimeBinConfig: TimeBinConfig!
    $includeMeanScore: Boolean!
  ) {
    project: node(id: $projectId) {
      ... on Project {
        evaluatorCount
        evaluators(first: $first, filter: $filter)
          @connection(key: "ProjectEvaluatorsTable_evaluators") {
          edges {
            node {
              ...ProjectEvaluatorsTable_row
              ...ProjectEvaluatorsTable_failures
                @arguments(timeRange: $timeRange)
              ...ProjectEvaluatorsTable_lag @arguments(timeRange: $timeRange)
              ...ProjectEvaluatorMeanScoreCell_scores
                @defer
                @arguments(
                  scoreTimeRange: $scoreTimeRange
                  scorePreviousTimeRange: $scorePreviousTimeRange
                  scoreTimeBinConfig: $scoreTimeBinConfig
                  includeMeanScore: $includeMeanScore
                )
              ...ProjectEvaluatorCost_cost
                @defer
                @arguments(timeRange: $timeRange)
            }
          }
          pageInfo {
            endCursor
            hasNextPage
          }
        }
      }
    }
  }
`;

export async function refetchProjectEvaluators({
  environment,
  projectId,
  filter,
  timeRange,
}: {
  environment: Environment;
  projectId: string;
  /**
   * The table's name search. The table renders a separate connection for each
   * search, so rows refetched under another one do not reach it.
   */
  filter: string;
  /**
   * The page time range. The variables derived from it must match the
   * evaluators table's, or the rows written here lack the fields it reads.
   */
  timeRange: OpenTimeRangeWithKey;
}): Promise<void> {
  const scoreWindow = getEvaluatorScoreWindow({
    timeRange,
    utcOffsetMinutes: getUTCOffsetMinutes(),
  });
  const trimmedFilter = filter.trim();
  await fetchQuery<refetchProjectEvaluatorsQuery>(
    environment,
    query,
    {
      projectId,
      first: PAGE_SIZE,
      filter: trimmedFilter ? { col: "name", value: trimmedFilter } : null,
      timeRange: {
        start: timeRange.start?.toISOString(),
        end: timeRange.end?.toISOString(),
      },
      scoreTimeRange: scoreWindow.timeRange,
      scorePreviousTimeRange: scoreWindow.previousTimeRange,
      scoreTimeBinConfig: scoreWindow.timeBinConfig,
      includeMeanScore: getStoredIncludeMeanScore(),
    },
    { fetchPolicy: "network-only" }
  ).toPromise();
}
