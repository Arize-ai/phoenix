import { use } from "react";
import type { PreloadedQuery } from "react-relay";
import type { GraphQLTaggedNode, OperationType } from "relay-runtime";
import invariant from "tiny-invariant";

import { useOwnedPreloadedQuery } from "@phoenix/hooks/useOwnedPreloadedQuery";

/**
 * The query of one overview card. It resolves once the viewer's role is known,
 * to null when the viewer cannot see the card, whose query is then never sent.
 */
export type OverviewQueryRef<TQuery extends OperationType> =
  Promise<PreloadedQuery<TQuery> | null>;

/**
 * Reads the query of an overview card, suspending until it loads. A card reads
 * its query for its link and for its body; both release the reference when the
 * card unmounts, and each retains the data it is showing until then.
 */
export function useOverviewQuery<TQuery extends OperationType>({
  query,
  queryRef,
}: {
  query: GraphQLTaggedNode;
  queryRef: OverviewQueryRef<TQuery>;
}): TQuery["response"] {
  const loadedQueryRef = use(queryRef);
  invariant(loadedQueryRef, "a visible card must have a query");
  return useOwnedPreloadedQuery<TQuery>({ query, queryRef: loadedQueryRef });
}
