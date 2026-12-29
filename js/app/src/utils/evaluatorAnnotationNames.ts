/** Mirrors the server's `result_annotation_names`. */
export function getEvaluatorAnnotationName({
  evaluatorName,
  outputName,
  outputCount,
}: {
  evaluatorName: string;
  outputName: string;
  outputCount: number;
}) {
  return outputCount > 1 ? `${evaluatorName}.${outputName}` : evaluatorName;
}

/**
 * The output a result annotation was written for, without the evaluator's
 * name, for places that already name the evaluator. An annotation named after
 * the evaluator alone, the only one it writes, keeps its name.
 */
export function getEvaluatorOutputName({
  evaluatorName,
  annotationName,
}: {
  evaluatorName: string;
  annotationName: string;
}) {
  const evaluatorNamePrefix = `${evaluatorName}.`;
  return annotationName.startsWith(evaluatorNamePrefix)
    ? annotationName.slice(evaluatorNamePrefix.length)
    : annotationName;
}
