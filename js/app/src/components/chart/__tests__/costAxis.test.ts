import { getCostAxisProps } from "../costAxis";

const showAllDataKeys = () => false;

function getTickLabels(costs: number[]) {
  const { ticks, tickFormatter } = getCostAxisProps({
    rows: costs.map((cost) => ({ cost })),
    dataKeys: ["cost"],
    isDataKeyHidden: showAllDataKeys,
  });
  return ticks?.map(tickFormatter);
}

describe("getCostAxisProps", () => {
  it("labels a sub-cent axis in dollars instead of scientific notation", () => {
    expect(getTickLabels([0.0034, 0.0012])).toEqual([
      "$0",
      "$0.001",
      "$0.002",
      "$0.003",
      "$0.004",
    ]);
  });

  it("labels each tick of a sub-cent axis differently", () => {
    expect(getTickLabels([0.0006])).toEqual([
      "$0",
      "$0.0002",
      "$0.0004",
      "$0.0006",
    ]);
  });

  it("labels an axis of fractions of a hundredth of a cent in scientific notation", () => {
    expect(getTickLabels([0.000012])).toEqual([
      "$0",
      "$2.50e-6",
      "$5.00e-6",
      "$7.50e-6",
      "$1.00e-5",
      "$1.25e-5",
    ]);
  });

  it("leaves the ticks to recharts when no cost is above zero", () => {
    const { domain, ticks, tickFormatter } = getCostAxisProps({
      rows: [{ cost: 0 }, { cost: 0 }],
      dataKeys: ["cost"],
      isDataKeyHidden: showAllDataKeys,
    });
    expect(domain).toBeUndefined();
    expect(ticks).toBeUndefined();
    expect([0, 1, 2].map(tickFormatter)).toEqual(["$0", "$1", "$2"]);
  });

  it("fits the axis to the tallest stack of series", () => {
    const { domain } = getCostAxisProps({
      rows: [
        { prompt: 0.0003, completion: 0.0005 },
        { prompt: 0.0002, completion: null },
        { prompt: 0.0004 },
      ],
      dataKeys: ["prompt", "completion"],
      isDataKeyHidden: showAllDataKeys,
    });
    expect(domain).toEqual([0, 0.0008]);
  });

  it("refits the axis to the series the legend leaves visible", () => {
    const { domain, ticks, tickFormatter } = getCostAxisProps({
      rows: [
        { prompt: 0.0003, completion: 0.0005 },
        { prompt: 0.0002, completion: 0.004 },
      ],
      dataKeys: ["prompt", "completion"],
      isDataKeyHidden: (dataKey) => dataKey === "completion",
    });
    expect(domain).toEqual([0, 0.0003]);
    expect(ticks?.map(tickFormatter)).toEqual([
      "$0",
      "$0.0001",
      "$0.0002",
      "$0.0003",
    ]);
  });
});
