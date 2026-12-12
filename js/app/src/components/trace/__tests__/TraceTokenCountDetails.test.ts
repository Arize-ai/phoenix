import { describe, expect, it } from "vitest";

import type { TraceTokenCountDetailsQuery$data } from "../__generated__/TraceTokenCountDetailsQuery.graphql";
import { getTraceTokenCountDetails } from "../TraceTokenCountDetails";

type TraceNode = Extract<
  TraceTokenCountDetailsQuery$data["node"],
  { __typename: "Trace" }
>;

/** A wrapping LLM span and its LLM child each report 900 input and 100 cache-read. */
const wrapperPair = {
  __typename: "Trace",
  rootSpan: {
    cumulativeTokenCountPrompt: 2000,
    cumulativeTokenCountCompletion: 0,
    cumulativeCostDetailSummaryEntries: [
      { tokenType: "input", isPrompt: true, value: { tokens: 1800 } },
      { tokenType: "cache_read", isPrompt: true, value: { tokens: 200 } },
    ],
  },
} as const satisfies TraceNode;

describe("getTraceTokenCountDetails", () => {
  it("keeps the headline and the split on the same cumulative scope", () => {
    expect(getTraceTokenCountDetails(wrapperPair)).toEqual({
      total: 2000,
      prompt: 2000,
      completion: 0,
      promptDetails: { input: 1800, cache_read: 200 },
      completionDetails: undefined,
    });
  });

  it("keeps cache-read tokens out of plain input for a wrapper pair", () => {
    const { promptDetails } = getTraceTokenCountDetails(wrapperPair);
    // 1,900 / 100 would mean one span's duplicated tokens were relabelled
    expect(promptDetails?.input).toBe(1800);
    expect(promptDetails?.cache_read).toBe(200);
  });

  it("reads the split from completion-side entries too", () => {
    const node = {
      ...wrapperPair,
      rootSpan: {
        cumulativeTokenCountPrompt: 100,
        cumulativeTokenCountCompletion: 50,
        cumulativeCostDetailSummaryEntries: [
          {
            tokenType: "output",
            isPrompt: false,
            value: { tokens: 50 },
          },
        ],
      },
    } as const satisfies TraceNode;
    expect(getTraceTokenCountDetails(node)).toEqual({
      total: 150,
      prompt: 100,
      completion: 50,
      promptDetails: undefined,
      completionDetails: { output: 50 },
    });
  });

  it("leaves out tokens for a trace without a root span", () => {
    expect(
      getTraceTokenCountDetails({ ...wrapperPair, rootSpan: null })
    ).toEqual({ total: null, prompt: null, completion: null });
  });
});
