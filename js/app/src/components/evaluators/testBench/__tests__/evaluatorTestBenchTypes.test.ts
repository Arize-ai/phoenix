import { shortenRecordId } from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";

describe("shortenRecordId", () => {
  it("keeps the first characters of a long hex id", () => {
    expect(
      shortenRecordId({
        recordId: "4bf92f3577b34da6a3ce929d0e0e4736",
        recordKind: "span",
      })
    ).toBe("4bf92f35");
  });

  it("keeps the distinguishing end of long dataset example ids that share a prefix", () => {
    expect(
      shortenRecordId({
        recordId: "typed-decisions:agent_trace_observability_000001",
        recordKind: "dataset",
      })
    ).toBe("…000001");
    expect(
      shortenRecordId({
        recordId: "RGF0YXNldEV4YW1wbGU6Mg==",
        recordKind: "dataset",
      })
    ).toBe("…U6Mg==");
  });

  it("returns a long, readable session id whole", () => {
    expect(
      shortenRecordId({
        recordId: "support-chat-2026-12-09",
        recordKind: "session",
      })
    ).toBe("support-chat-2026-12-09");
  });

  it("returns short ids whole", () => {
    expect(
      shortenRecordId({ recordId: "example-12", recordKind: "dataset" })
    ).toBe("example-12");
  });
});
