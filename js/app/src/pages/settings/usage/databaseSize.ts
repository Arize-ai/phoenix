/**
 * The number of tables listed by name before the rest are summed as one row.
 */
const DEFAULT_NUM_NAMED_TABLES = 8;

/**
 * One row of the database's size by table: a named table, or the sum of the
 * smaller tables that are not listed by name.
 */
export type DatabaseTableSize =
  | {
      kind: "table";
      tableName: string;
      numBytes: number;
    }
  | {
      kind: "otherTables";
      numTables: number;
      numBytes: number;
    };

/**
 * The total size of the database from the size of each of its tables.
 */
export function sumTableBytes(
  tableStats: readonly { readonly numBytes: number }[]
): number {
  return tableStats.reduce((total, table) => total + table.numBytes, 0);
}

/**
 * Ranks tables from largest to smallest and sums the tables after the first
 * `numNamedTables` into one row, so the breakdown stays short.
 * @param params.tableStats - the size of each table
 * @param params.numNamedTables - the number of tables listed by name
 */
export function rankTableSizes({
  tableStats,
  numNamedTables = DEFAULT_NUM_NAMED_TABLES,
}: {
  tableStats: readonly {
    readonly tableName: string;
    readonly numBytes: number;
  }[];
  numNamedTables?: number;
}): DatabaseTableSize[] {
  const rankedTables = [...tableStats].sort(
    (first, second) =>
      second.numBytes - first.numBytes ||
      first.tableName.localeCompare(second.tableName)
  );
  const hasOtherTables = rankedTables.length > numNamedTables + 1;
  const namedTables = hasOtherTables
    ? rankedTables.slice(0, numNamedTables)
    : rankedTables;
  const rows: DatabaseTableSize[] = namedTables.map((table) => ({
    kind: "table",
    tableName: table.tableName,
    numBytes: table.numBytes,
  }));
  if (hasOtherTables) {
    const otherTables = rankedTables.slice(numNamedTables);
    rows.push({
      kind: "otherTables",
      numTables: otherTables.length,
      numBytes: sumTableBytes(otherTables),
    });
  }
  return rows;
}

/**
 * The share of the capacity at which database usage shows as high.
 */
const HIGH_DATABASE_USAGE_RATIO = 0.9;

/**
 * Whether the database uses a high share of its capacity. Usage is never
 * high without a capacity.
 * @param params.usedBytes - the space the database uses
 * @param params.capacityBytes - the allocated capacity, or null when none is set
 */
export function isDatabaseUsageHigh({
  usedBytes,
  capacityBytes,
}: {
  usedBytes: number;
  capacityBytes: number | null;
}): boolean {
  return (
    capacityBytes != null &&
    capacityBytes > 0 &&
    usedBytes / capacityBytes >= HIGH_DATABASE_USAGE_RATIO
  );
}

/**
 * Whether to warn about a retention policy: it keeps every trace while the
 * database is almost full.
 */
export function isRetentionFillingDatabase({
  isRetentionInfinite,
  usedBytes,
  capacityBytes,
}: {
  isRetentionInfinite: boolean;
  usedBytes: number;
  capacityBytes: number | null;
}): boolean {
  return (
    isRetentionInfinite && isDatabaseUsageHigh({ usedBytes, capacityBytes })
  );
}
