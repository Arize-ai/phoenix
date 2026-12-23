import { css } from "@emotion/react";

import { Card, Link, TextSkeleton } from "@phoenix/components";

import type { UsageStats_query$key } from "./__generated__/UsageStats_query.graphql";
import { UsageOverviewSkeleton } from "./UsageOverview";
import { UsageStats } from "./UsageStats";

const USAGE_AND_RETENTION_PATH = "/settings/data";

const usageSummaryCardSkeletonCSS = css`
  .usage-summary-card-skeleton__header {
    display: flex;
    align-items: center;
    height: var(--global-card-header-height);
    padding: 0 var(--global-dimension-size-200);
  }
`;

/**
 * A summary of the database's size, the spans ingested over the last
 * `numDays` days and the default retention policy, linking to the Usage &
 * Retention settings.
 */
export function UsageSummaryCard({
  query,
  numDays,
  currentStart,
}: {
  query: UsageStats_query$key;
  numDays: number;
  /** The start of the summarized period. */
  currentStart: Date;
}) {
  return (
    <Card
      title="Usage"
      extra={<Link to={USAGE_AND_RETENTION_PATH}>View usage & retention</Link>}
    >
      <UsageStats
        query={query}
        numDays={numDays}
        currentStart={currentStart}
        policiesHref={USAGE_AND_RETENTION_PATH}
      />
    </Card>
  );
}

/**
 * {@link UsageSummaryCard} while it loads: the header of the card above its
 * figures, without the card's frame.
 */
export function UsageSummaryCardSkeleton() {
  return (
    <div css={usageSummaryCardSkeletonCSS}>
      <div className="usage-summary-card-skeleton__header" aria-hidden>
        <TextSkeleton size="M" width="var(--global-dimension-size-1200)" />
      </div>
      <UsageOverviewSkeleton />
    </div>
  );
}
