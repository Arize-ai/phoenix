import type { LoaderFunctionArgs } from "react-router";
import { redirect } from "react-router";
import invariant from "tiny-invariant";

import { OPEN_VERSIONS_PARAM } from "@phoenix/constants/searchParams";

/**
 * Dataset versions used to be their own tab. They are now an aside beside the
 * examples table, so old links land there with the aside open.
 */
export function datasetVersionsRedirectLoader({ params }: LoaderFunctionArgs) {
  const { datasetId } = params;
  invariant(datasetId, "Dataset ID is required");
  return redirect(
    `/datasets/${datasetId}/examples?${new URLSearchParams({ [OPEN_VERSIONS_PARAM]: "true" })}`
  );
}
