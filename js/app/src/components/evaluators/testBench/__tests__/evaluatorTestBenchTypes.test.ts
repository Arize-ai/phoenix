import { shortenRecordId } from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";

describe("shortenRecordId", () => {
  it("keeps the first characters of a long hex id", () => {
    expect(shortenRecordId("4bf92f3577b34da6a3ce929d0e0e4736")).toBe(
      "4bf92f35"
    );
  });

  it("keeps the distinguishing end of long dataset example ids that share a prefix", () => {
    expect(
      shortenRecordId("typed-decisions:agent_trace_observability_000001")
    ).toBe("…000001");
    expect(shortenRecordId("RGF0YXNldEV4YW1wbGU6Mg==")).toBe("…U6Mg==");
  });

  it("returns short ids whole", () => {
    expect(shortenRecordId("example-12")).toBe("example-12");
  });
});
