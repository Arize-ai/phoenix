import type { DatasetIdentifier } from "../types/evaluators";

/**
 * Resolves a {@link DatasetIdentifier} to the string the REST
 * `dataset_identifier` path parameter expects.
 */
export function resolveDatasetIdentifier(
  identifier: DatasetIdentifier
): string {
  if ("dataset" in identifier) return identifier.dataset;
  if ("datasetId" in identifier) return identifier.datasetId;
  return identifier.datasetName;
}
