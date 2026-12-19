/**
 * The total size of the database from the size of each of its tables.
 */
export function sumTableBytes(
  tableStats: readonly { readonly numBytes: number }[]
): number {
  return tableStats.reduce((total, table) => total + table.numBytes, 0);
}
