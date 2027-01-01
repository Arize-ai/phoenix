import type { ReactNode } from "react";
import { useResolvedPath, useSearchParams } from "react-router";

import { Link } from "@phoenix/components";
import { getTraceDetailsPath } from "@phoenix/utils/urlUtils";

/**
 * Links to a trace's details from a table cell.
 *
 * The link reads the URL itself rather than through its column definition, so
 * a URL change renders the links again without rebuilding every column, which
 * would render every row of the table again.
 */
export function TraceDetailsLink({
  traceId,
  spanNodeId,
  children,
}: {
  traceId: string;
  spanNodeId?: string | null;
  children: ReactNode;
}) {
  const [searchParams] = useSearchParams();
  const basePath = useResolvedPath(".").pathname;
  return (
    <Link
      to={getTraceDetailsPath({ basePath, traceId, spanNodeId, searchParams })}
    >
      {children}
    </Link>
  );
}
