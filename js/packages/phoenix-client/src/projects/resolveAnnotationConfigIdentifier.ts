import type { AnnotationConfigIdentifier } from "../types/annotationConfigs";

/**
 * Resolves an {@link AnnotationConfigIdentifier} union to a plain string
 * suitable for the REST `config_identifier` path parameter.
 */
export function resolveAnnotationConfigIdentifier(
  identifier: AnnotationConfigIdentifier
): string {
  if (identifier.config !== undefined) return identifier.config;
  if (identifier.configId !== undefined) return identifier.configId;
  return identifier.configName;
}
