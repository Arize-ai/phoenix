import { graphql } from "react-relay";

import { Icon, Icons } from "@phoenix/components";
import {
  createPolicyRuleSummaryText,
  isRetentionRuleInfinite,
} from "@phoenix/utils/retentionPolicyUtils";

import {
  isRetentionFillingDatabase,
  sumTableBytes,
} from "../usage/databaseSize";
import { formatNumProjects } from "../usage/formatNumProjects";
import type { DefaultRetentionOverviewCardQuery } from "./__generated__/DefaultRetentionOverviewCardQuery.graphql";
import type { RenderOverviewSummary } from "./OverviewCard";
import { OverviewCard } from "./OverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const defaultRetentionOverviewCardGql = graphql`
  query DefaultRetentionOverviewCardQuery {
    dbTableStats {
      numBytes
    }
    dbStorageCapacityBytes
    defaultProjectTraceRetentionPolicy {
      id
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
      projects(first: 1000) {
        pageInfo {
          hasNextPage
        }
        edges {
          node {
            id
          }
        }
      }
    }
  }
`;

type DefaultRetentionOverviewCardProps = {
  queryRef: OverviewQueryRef<DefaultRetentionOverviewCardQuery>;
};

function DefaultRetentionSummary({
  queryRef,
  children,
}: DefaultRetentionOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const data = useOverviewQuery<DefaultRetentionOverviewCardQuery>({
    query: defaultRetentionOverviewCardGql,
    queryRef,
  });
  const { rule, projects } = data.defaultProjectTraceRetentionPolicy;
  const isFillingUp = isRetentionFillingDatabase({
    isRetentionInfinite: isRetentionRuleInfinite(rule),
    usedBytes: sumTableBytes(data.dbTableStats),
    capacityBytes: data.dbStorageCapacityBytes ?? null,
  });
  return children({
    value: createPolicyRuleSummaryText(rule),
    qualifier: formatNumProjects({
      numProjects: projects.edges.length,
      hasMoreProjects: projects.pageInfo.hasNextPage,
    }),
    visual: isFillingUp ? (
      <Icon
        svg={<Icons.AlertTriangle />}
        color="warning"
        role="img"
        aria-label="Traces are never deleted and the database is almost full"
      />
    ) : undefined,
  });
}

/**
 * The rule of the default retention policy and the number of projects on it.
 * It warns when the rule keeps every trace and the database is almost full.
 */
export function DefaultRetentionOverviewCard({
  queryRef,
}: DefaultRetentionOverviewCardProps) {
  return (
    <OverviewCard
      name="Default retention"
      icon={<Icons.Clock />}
      to="/settings/data"
      linkLabel="Manage"
      renderSummary={(render) => (
        <DefaultRetentionSummary queryRef={queryRef}>
          {render}
        </DefaultRetentionSummary>
      )}
    />
  );
}
