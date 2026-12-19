import { type To, useMatches } from "react-router";

import type { CopyActionMenuItem } from "@phoenix/components";

/**
 * A breadcrumb's text. A route whose loader does not wait for the name, so
 * the page can show its skeleton at once, hands over the name as a promise
 * and the breadcrumb resolves it on its own.
 */
export type Crumb = string | Promise<string>;
export type CrumbFn = (data: unknown) => Crumb;
/**
 * @deprecated Use CopyActionMenuItem from @phoenix/components instead
 */
export type CopyItem = CopyActionMenuItem;
/**
 * The items a breadcrumb's copy menu offers, from the route's loader data and
 * the breadcrumb's text once it has resolved.
 */
export type CopyFn<TData = unknown> = ({
  data,
  crumb,
}: {
  data: TData;
  crumb: string;
}) => CopyActionMenuItem[];
/**
 * Resolves a custom destination for the preceding breadcrumb.
 * @param params - Breadcrumb navigation context.
 * @param params.parentPathname - The matched pathname of the preceding crumb.
 * @param params.search - The current URL search string.
 */
export type ParentCrumbToFn = (params: {
  parentPathname: string;
  search: string;
}) => To;
type Matches = ReturnType<typeof useMatches>;
type Match = Matches[number];
type RouteMatchWithCrumb = Match & {
  handle: {
    crumb: CrumbFn;
    copy?: CopyFn;
    crumbSearchParams?: readonly string[];
    parentCrumbTo?: ParentCrumbToFn;
  };
};

function isRouteMatchWithCrumb(match: Match): match is RouteMatchWithCrumb {
  return (
    typeof match.handle == "object" &&
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    typeof (match.handle as any)?.crumb === "function"
  );
}

/**
 * Returns the matches with crumb function.
 * @returns The matches with crumb function.
 */
export const useMatchesWithCrumb = () => {
  const matches = useMatches();
  // Get rid of any matches that don't have handle and crumb
  const matchesWithCrumb = matches.filter(isRouteMatchWithCrumb);
  return matchesWithCrumb;
};
