import { css } from "@emotion/react";

import type {
  BreakdownDimension,
  BreakdownSegment,
} from "@phoenix/components/chart";
import {
  BreakdownTable,
  getCategoryChartColor,
  SegmentChart,
  useCategoryChartColors,
  useSequentialChartColors,
} from "@phoenix/components/chart";
import { assertUnreachable } from "@phoenix/typeUtils";
import { storageSizeFormatter } from "@phoenix/utils/storageSizeFormatUtils";

import type { DatabaseTableSize } from "./databaseSize";

const OTHER_TABLES_KEY = "other-tables";

const BAR_HEIGHT = 10;

/**
 * The smallest share of the bar a table must take to be drawn in it. Smaller
 * tables would read as gaps between segments; the table below still lists them.
 */
const MIN_BAR_SHARE = 0.002;

const databaseTableBreakdownCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  .breakdown-table {
    max-width: var(--global-dimension-size-6000);
  }
`;

function getSegmentKey(tableSize: DatabaseTableSize): string {
  switch (tableSize.kind) {
    case "table":
      return tableSize.tableName;
    case "otherTables":
      return OTHER_TABLES_KEY;
    default:
      return assertUnreachable(tableSize);
  }
}

function getSegmentLabel(tableSize: DatabaseTableSize): string {
  switch (tableSize.kind) {
    case "table":
      return tableSize.tableName;
    case "otherTables":
      return `${tableSize.numTables} other tables`;
    default:
      return assertUnreachable(tableSize);
  }
}

/**
 * The space each table uses: a bar of the tables against the database's
 * capacity, or against the space used when no capacity is set, over a table
 * of each one's size and share of the space used.
 */
export function DatabaseTableBreakdown({
  tableSizes,
  usedBytes,
  capacityBytes,
}: {
  /** The tables in the order to list them, from `rankTableSizes`. */
  tableSizes: readonly DatabaseTableSize[];
  usedBytes: number;
  /** The allocated capacity, or null when none is set. */
  capacityBytes: number | null;
}) {
  const categoryColors = useCategoryChartColors();
  const otherTablesColor = useSequentialChartColors().gray500;
  const segments: BreakdownSegment[] = tableSizes.map((tableSize, index) => ({
    key: getSegmentKey(tableSize),
    label: getSegmentLabel(tableSize),
    color:
      tableSize.kind === "otherTables"
        ? otherTablesColor
        : getCategoryChartColor({ index, colors: categoryColors }),
  }));
  const sizeDimension: BreakdownDimension = {
    key: "size",
    label: "Size",
    total: usedBytes,
    values: Object.fromEntries(
      tableSizes.map((tableSize) => [
        getSegmentKey(tableSize),
        tableSize.numBytes,
      ])
    ),
    formatter: storageSizeFormatter,
  };
  const hasCapacity = capacityBytes != null && capacityBytes > usedBytes;
  const barTotalBytes = hasCapacity ? capacityBytes : usedBytes;
  const barSegments = segments.flatMap((segment) => {
    const numBytes = sizeDimension.values[segment.key] ?? 0;
    const isVisible =
      barTotalBytes > 0 && numBytes / barTotalBytes >= MIN_BAR_SHARE;
    return isVisible
      ? [{ name: segment.key, value: numBytes, color: segment.color }]
      : [];
  });
  return (
    <div css={databaseTableBreakdownCSS}>
      <div aria-hidden="true">
        <SegmentChart
          height={BAR_HEIGHT}
          showTrack={hasCapacity}
          totalValue={barTotalBytes}
          segments={barSegments}
        />
      </div>
      <BreakdownTable segments={segments} dimensions={[sizeDimension]} />
    </div>
  );
}
