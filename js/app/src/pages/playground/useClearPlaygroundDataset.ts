import { useSearchParams } from "react-router";

import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { clearExperimentCompareSlideoverSelection } from "@phoenix/pages/experiment/compareSlideover";

/**
 * Clear the loaded dataset from the playground store and from the URL, which
 * is what the dataset picker's clear button does. Shared so other surfaces
 * that must drop the dataset (choosing a decision model) leave the page in
 * the same state the picker would.
 */
export function useClearPlaygroundDataset(): () => void {
  const setDatasetId = usePlaygroundContext((state) => state.setDatasetId);
  const [, setSearchParams] = useSearchParams();
  return () => {
    setDatasetId(null);
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.delete("datasetId");
      next.delete("splitId");
      return removeDatasetExampleSelection(next);
    });
  };
}

/**
 * Returns a copy of the search params without what names an example of the
 * loaded dataset or one of its experiments: the open example drawer, and the
 * compare slideover's example, compared experiment and repetitions.
 */
export function removeDatasetExampleSelection(
  searchParams: URLSearchParams
): URLSearchParams {
  const nextSearchParams =
    clearExperimentCompareSlideoverSelection(searchParams);
  nextSearchParams.delete("exampleId");
  return nextSearchParams;
}
