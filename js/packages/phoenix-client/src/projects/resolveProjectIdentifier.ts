import type { ProjectIdentifier } from "../types/projects";

/**
 * Resolves a {@link ProjectIdentifier} union to a plain string
 * suitable for the REST `project_identifier` path parameter.
 */
export function resolveProjectIdentifier(
  identifier: ProjectIdentifier
): string {
  if ("project" in identifier) return identifier.project;
  if ("projectId" in identifier) return identifier.projectId;
  return identifier.projectName;
}
