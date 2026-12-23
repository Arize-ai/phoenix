/**
 * Client-side parser for server-issued `RedactedString` and `SealedString` values; the
 * wire format is defined in, and must match, `src/phoenix/server/redaction.py`.
 */

const DELIM = "\ue000";
const MARKER = "REDACTED";
const WIRE_PREFIX = `${DELIM}${MARKER}${DELIM}`;

/** True if `value` is a server-issued redacted token. */
export function isRedacted(value: string | null | undefined): value is string {
  return typeof value === "string" && value.startsWith(WIRE_PREFIX);
}

function previewOf(value: string): string | null {
  const rest = value.slice(WIRE_PREFIX.length);
  const i = rest.indexOf(DELIM);
  if (i < 0) return null;
  const preview = rest.slice(0, i);
  return preview || null;
}

/**
 * Human-readable mask like `••••xyz9` for use in UI hints. Returns null when
 * the value is not a redacted token.
 */
export function redactedPreviewText(
  value: string | null | undefined
): string | null {
  if (!isRedacted(value)) return null;
  const preview = previewOf(value);
  return preview ? `••••${preview}` : "••••••••";
}
