import { useMemo } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import type {
  TraceTokenCountDetailsQuery,
  TraceTokenCountDetailsQuery$data,
} from "./__generated__/TraceTokenCountDetailsQuery.graphql";
import {
  getTokenCountDetailsFromCostDetails,
  TokenCountDetails,
  type TokenCountDetailsProps,
} from "./TokenCountDetails";

type TraceNode = Extract<
  TraceTokenCountDetailsQuery$data["node"],
  { __typename: "Trace" }
>;

/**
 * Token totals and per-token-type details for a trace, both read from the
 * root span's cumulative counts so that the headline and the breakdown share
 * one scope. The trace's own `costDetailSummaryEntries` skip a wrapping LLM
 * span that an LLM child repeats, so mixing them with the cumulative totals
 * would attribute the skipped tokens to plain input.
 */
export function getTraceTokenCountDetails(
  node: TraceNode
): TokenCountDetailsProps {
  const { rootSpan } = node;
  if (rootSpan == null) {
    return { total: null, prompt: null, completion: null };
  }
  const prompt = rootSpan.cumulativeTokenCountPrompt ?? 0;
  const completion = rootSpan.cumulativeTokenCountCompletion ?? 0;
  const { promptDetails, completionDetails } =
    getTokenCountDetailsFromCostDetails(
      rootSpan.cumulativeCostDetailSummaryEntries
    );
  return {
    total: prompt + completion,
    prompt,
    completion,
    promptDetails,
    completionDetails,
  };
}

export function TraceTokenCountDetails(props: { traceNodeId: string }) {
  const data = useLazyLoadQuery<TraceTokenCountDetailsQuery>(
    graphql`
      query TraceTokenCountDetailsQuery($nodeId: ID!) {
        node(id: $nodeId) {
          __typename
          ... on Trace {
            rootSpan {
              cumulativeTokenCountPrompt
              cumulativeTokenCountCompletion
              cumulativeCostDetailSummaryEntries {
                tokenType
                isPrompt
                value {
                  tokens
                }
              }
            }
          }
        }
      }
    `,
    { nodeId: props.traceNodeId }
  );

  const tokenData = useMemo(() => {
    if (data.node.__typename === "Trace") {
      return getTraceTokenCountDetails(data.node);
    }

    return {
      total: null,
      prompt: null,
      completion: null,
    };
  }, [data.node]);

  return <TokenCountDetails {...tokenData} />;
}
