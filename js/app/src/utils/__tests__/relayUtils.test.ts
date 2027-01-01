import { FRAGMENT_OWNER_KEY } from "relay-runtime";
import { describe, expect, it } from "vitest";

import { isRelayDataEqual } from "../relayUtils";

function makeSpan({
  name = "llm",
  owner = { identifier: "query-1" },
}: { name?: string; owner?: object } = {}) {
  return {
    id: "Span:1",
    name,
    trace: { traceId: "trace-1" },
    spanAnnotations: [{ name: "correctness", score: 1 }],
    __fragments: { AnnotationSummaryGroup: {} },
    [FRAGMENT_OWNER_KEY]: owner,
  };
}

describe("isRelayDataEqual", () => {
  it("treats the same record read by two requests as equal", () => {
    expect(
      isRelayDataEqual(
        makeSpan({ owner: { identifier: "query-1" } }),
        makeSpan({ owner: { identifier: "query-2" } })
      )
    ).toBe(true);
  });

  it("tells a changed field apart", () => {
    expect(isRelayDataEqual(makeSpan(), makeSpan({ name: "chain" }))).toBe(
      false
    );
  });

  it("tells a changed nested field apart", () => {
    const next = makeSpan();
    next.spanAnnotations = [{ name: "correctness", score: 0 }];
    expect(isRelayDataEqual(makeSpan(), next)).toBe(false);
  });

  it("tells an added key apart", () => {
    expect(isRelayDataEqual(makeSpan(), { ...makeSpan(), extra: 1 })).toBe(
      false
    );
  });
});
