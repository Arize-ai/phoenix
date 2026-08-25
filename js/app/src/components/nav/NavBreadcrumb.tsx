import { Link, useLocation, useSearchParams } from "react-router";

import {
  Breadcrumb,
  Breadcrumbs,
  CopyActionMenu,
  Flex,
} from "@phoenix/components";
import { useMatchesWithCrumb } from "@phoenix/hooks/useMatchesWithCrumb";

export function NavBreadcrumb() {
  const matchesWithCrumb = useMatchesWithCrumb();
  const { search } = useLocation();
  const [searchParams] = useSearchParams();
  const numMatches = matchesWithCrumb.length;
  return (
    <Breadcrumbs size="L">
      {matchesWithCrumb.map((match, index) => {
        const crumb = match.handle.crumb(match.loaderData);
        const copyableItems = match.handle.copy
          ? match.handle?.copy(match.loaderData)
          : [];
        const isLastCrumb = index === numMatches - 1;
        const showCopyableItems = isLastCrumb && copyableItems.length;
        const preservedSearchParams = new URLSearchParams();
        for (const param of match.handle.crumbSearchParams ?? []) {
          for (const value of searchParams.getAll(param)) {
            preservedSearchParams.append(param, value);
          }
        }
        const nextMatch = matchesWithCrumb[index + 1];
        const breadcrumbDestination = nextMatch?.handle.parentCrumbTo?.({
          parentPathname: match.pathname,
          search,
        }) ?? {
          pathname: match.pathname,
          search: preservedSearchParams.toString(),
        };
        return (
          <Breadcrumb key={index}>
            <Flex direction="row" gap="size-100">
              <Link to={breadcrumbDestination} title={crumb}>
                {crumb}
              </Link>
              {showCopyableItems ? (
                <CopyActionMenu items={copyableItems} />
              ) : null}
            </Flex>
          </Breadcrumb>
        );
      })}
    </Breadcrumbs>
  );
}
