import {
  isDatabaseUsageHigh,
  rankTableSizes,
  sumTableBytes,
} from "../databaseSize";

describe("sumTableBytes", () => {
  it("adds the size of every table", () => {
    expect(sumTableBytes([{ numBytes: 300 }, { numBytes: 200 }])).toBe(500);
    expect(sumTableBytes([])).toBe(0);
  });
});

describe("rankTableSizes", () => {
  it("orders tables by size, then name", () => {
    expect(
      rankTableSizes({
        tableStats: [
          { tableName: "traces", numBytes: 100 },
          { tableName: "spans", numBytes: 900 },
          { tableName: "annotations", numBytes: 100 },
        ],
      })
    ).toEqual([
      { kind: "table", tableName: "spans", numBytes: 900 },
      { kind: "table", tableName: "annotations", numBytes: 100 },
      { kind: "table", tableName: "traces", numBytes: 100 },
    ]);
  });

  it("sums the tables after the named ones into one row", () => {
    expect(
      rankTableSizes({
        tableStats: [
          { tableName: "users", numBytes: 5 },
          { tableName: "spans", numBytes: 900 },
          { tableName: "projects", numBytes: 10 },
          { tableName: "traces", numBytes: 100 },
        ],
        numNamedTables: 2,
      })
    ).toEqual([
      { kind: "table", tableName: "spans", numBytes: 900 },
      { kind: "table", tableName: "traces", numBytes: 100 },
      { kind: "otherTables", numTables: 2, numBytes: 15 },
    ]);
  });

  it("names a single remaining table instead of summing it", () => {
    expect(
      rankTableSizes({
        tableStats: [
          { tableName: "spans", numBytes: 900 },
          { tableName: "traces", numBytes: 100 },
          { tableName: "users", numBytes: 5 },
        ],
        numNamedTables: 2,
      })
    ).toEqual([
      { kind: "table", tableName: "spans", numBytes: 900 },
      { kind: "table", tableName: "traces", numBytes: 100 },
      { kind: "table", tableName: "users", numBytes: 5 },
    ]);
  });
});

describe("isDatabaseUsageHigh", () => {
  it("is high from 90% of the capacity", () => {
    expect(isDatabaseUsageHigh({ usedBytes: 89, capacityBytes: 100 })).toBe(
      false
    );
    expect(isDatabaseUsageHigh({ usedBytes: 90, capacityBytes: 100 })).toBe(
      true
    );
  });

  it("is never high without a capacity", () => {
    expect(isDatabaseUsageHigh({ usedBytes: 90, capacityBytes: null })).toBe(
      false
    );
    expect(isDatabaseUsageHigh({ usedBytes: 90, capacityBytes: 0 })).toBe(
      false
    );
  });
});
