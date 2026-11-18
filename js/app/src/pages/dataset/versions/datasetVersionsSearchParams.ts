/**
 * Search param that opens the versions drawer over the selected dataset tab.
 * The tab lives in the path and the drawer in the query string, so each can
 * change without the other.
 */
export const DATASET_VERSIONS_SEARCH_PARAM = "versions";

export const DATASET_VERSIONS_OPEN_VALUE = "open";

export function getIsDatasetVersionsOpen(
  searchParams: URLSearchParams
): boolean {
  return (
    searchParams.get(DATASET_VERSIONS_SEARCH_PARAM) ===
    DATASET_VERSIONS_OPEN_VALUE
  );
}
