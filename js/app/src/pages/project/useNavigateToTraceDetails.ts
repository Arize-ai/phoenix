import { useCallback, useEffect, useRef } from "react";
import { useNavigate, useResolvedPath, useSearchParams } from "react-router";

import { getTraceDetailsPath } from "@phoenix/utils/urlUtils";

/**
 * Returns a function that opens a trace's details, keeping the URL state
 * {@link getTraceDetailsPath} preserves.
 *
 * The function keeps its identity when the URL changes, so the memoized rows
 * that call it do not all render again each time a trace is opened. It reads
 * the location as of the last commit.
 */
export function useNavigateToTraceDetails() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const basePath = useResolvedPath(".").pathname;
  const locationRef = useRef({ basePath, searchParams });
  useEffect(() => {
    locationRef.current = { basePath, searchParams };
  }, [basePath, searchParams]);
  return useCallback(
    ({ traceId, spanNodeId }: { traceId: string; spanNodeId?: string }) => {
      navigate(
        getTraceDetailsPath({ ...locationRef.current, traceId, spanNodeId })
      );
    },
    [navigate]
  );
}
