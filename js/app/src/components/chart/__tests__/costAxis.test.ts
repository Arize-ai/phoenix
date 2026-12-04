import { getCostAxisProps } from "../costAxis";

function getTickLabels(values: number[]) {
  const { ticks, tickFormatter } = getCostAxisProps({ values });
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
      values: [0, 0],
    });
    expect(domain).toBeUndefined();
    expect(ticks).toBeUndefined();
    expect(tickFormatter(0)).toEqual("$0");
  });
});
