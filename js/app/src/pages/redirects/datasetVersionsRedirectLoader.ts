import type { LoaderFunctionArgs } from "react-router";
import { redirect } from "react-router";
import invariant from "tiny-invariant";

import {
  DATASET_VERSIONS_OPEN_VALUE,
  DATASET_VERSIONS_SEARCH_PARAM,
} from "@phoenix/pages/dataset/versions/datasetVersionsSearchParams";

/**
 * Dataset versions used to be their own tab. Old links open the versions
 * drawer over the default tab instead.
 */
export function datasetVersionsRedirectLoader({ params }: LoaderFunctionArgs) {
  const { datasetId } = params;
  invariant(datasetId, "Dataset ID is required");
  const search = new URLSearchParams({
    [DATASET_VERSIONS_SEARCH_PARAM]: DATASET_VERSIONS_OPEN_VALUE,
  });
  return redirect(`/datasets/${datasetId}/experiments?${search}`);
}
