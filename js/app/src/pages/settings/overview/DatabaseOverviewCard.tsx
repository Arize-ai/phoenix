import { graphql } from "react-relay";

import { Icons } from "@phoenix/components";
import { storageSizeFormatter } from "@phoenix/utils/storageSizeFormatUtils";

import { isDatabaseUsageHigh, sumTableBytes } from "../usage/databaseSize";
import { UsageMeter } from "../usage/UsageMeter";
import type { DatabaseOverviewCardQuery } from "./__generated__/DatabaseOverviewCardQuery.graphql";
import type { RenderOverviewSummary } from "./OverviewCard";
import { OverviewCard } from "./OverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const databaseOverviewCardGql = graphql`
  query DatabaseOverviewCardQuery {
    dbTableStats {
      numBytes
    }
    dbStorageCapacityBytes
  }
`;

type DatabaseOverviewCardProps = {
  queryRef: OverviewQueryRef<DatabaseOverviewCardQuery>;
};

function DatabaseSummary({
  queryRef,
  children,
}: DatabaseOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const data = useOverviewQuery<DatabaseOverviewCardQuery>({
    query: databaseOverviewCardGql,
    queryRef,
  });
  const usedBytes = sumTableBytes(data.dbTableStats);
  const value = storageSizeFormatter(usedBytes);
  const capacityBytes = data.dbStorageCapacityBytes ?? 0;
  if (capacityBytes <= 0) {
    return children({ value });
  }
  return children({
    value,
    qualifier: `of ${storageSizeFormatter(capacityBytes)}`,
    chart: (
      <UsageMeter
        value={usedBytes}
        maxValue={capacityBytes}
        label="Database space used"
        isHigh={isDatabaseUsageHigh({ usedBytes, capacityBytes })}
      />
    ),
  });
}

/**
 * The size of the database, out of its capacity when one is set.
 */
export function DatabaseOverviewCard({ queryRef }: DatabaseOverviewCardProps) {
  return (
    <OverviewCard
      name="Database"
      icon={<Icons.Database />}
      to="/settings/data"
      linkLabel="View"
      renderSummary={(render) => (
        <DatabaseSummary queryRef={queryRef}>{render}</DatabaseSummary>
      )}
    />
  );
}
