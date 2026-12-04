/**
 * The annotation name a result is stored under: the binding's name when the
 * binding has at most one output, otherwise `{binding}.{output}`. Mirrors the
 * server's `result_annotation_names`.
 */
export function getBindingAnnotationName({
  bindingName,
  outputName,
  outputCount,
}: {
  bindingName: string;
  outputName: string;
  outputCount: number;
}): string {
  return outputCount > 1 ? `${bindingName}.${outputName}` : bindingName;
}
