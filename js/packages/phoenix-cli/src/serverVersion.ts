import type { SemanticVersion } from "@arizeai/phoenix-client";

/**
 * Parse the body of `GET /arize_phoenix_version` into a version triple.
 *
 * Only the first three dot-separated parts are read, and each is read as a
 * leading integer, so Python release suffixes such as `13.5.0rc1` still parse.
 */
export function parseServerVersion(rawVersion: string): SemanticVersion | null {
  const parts = rawVersion.trim().split(".");
  if (parts.length < 3) return null;
  const major = parseInt(parts[0]!, 10);
  const minor = parseInt(parts[1]!, 10);
  const patch = parseInt(parts[2]!, 10);
  if (
    Number.isNaN(major) ||
    Number.isNaN(minor) ||
    Number.isNaN(patch) ||
    major < 0 ||
    minor < 0 ||
    patch < 0
  ) {
    return null;
  }
  return [major, minor, patch];
}

/**
 * Format a version triple as `major.minor.patch`.
 */
export function formatServerVersion(version: SemanticVersion): string {
  return version.join(".");
}
