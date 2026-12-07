import { z } from "zod";

import { isObject } from "@phoenix/typeUtils";
import { isRedacted } from "@phoenix/utils/redactionUtils";

/**
 * Detect duplicate keys in raw JSON string before parsing.
 * This is necessary because JSON.parse() silently overwrites duplicates.
 *
 * IMPORTANT: This is intentionally conservative - for complex nested JSON,
 * we skip duplicate detection and let JSON.parse handle it. This avoids
 * false positives while catching the common case of flat HTTP headers.
 */
function detectDuplicateKeys(jsonString: string): string | null {
  const trimmed = jsonString.trim();

  // Quick validation: must be an object
  if (!trimmed.startsWith("{") || !trimmed.endsWith("}")) {
    return null;
  }

  // Conservative approach: if we detect nested objects/arrays, skip duplicate check
  // This avoids false positives from nested structures
  const hasNestedStructures = /[{}[\]]/.test(trimmed.slice(1, -1));
  if (hasNestedStructures) {
    return null; // Skip duplicate detection for complex JSON
  }

  // For simple flat objects, use regex to find all quoted strings followed by colon
  const keyMatches = trimmed.match(/"([^"\\]|\\.)*"\s*:/g);
  if (!keyMatches) return null;

  const keys = keyMatches.map((match) => {
    const quotedKey = match.slice(0, match.indexOf(":"));
    try {
      // Use JSON.parse to properly handle escape sequences
      return JSON.parse(quotedKey);
    } catch {
      return quotedKey; // Fallback for malformed keys
    }
  });

  // Check for exact duplicates
  const seenKeys = new Set<string>();
  for (const key of keys) {
    if (seenKeys.has(key)) {
      return "Duplicate keys found in JSON object";
    }
    seenKeys.add(key);
  }

  // Check for case-insensitive duplicates (HTTP headers)
  const seenLowerKeys = new Set<string>();
  for (const key of keys) {
    const lowerKey = key.toLowerCase();
    if (seenLowerKeys.has(lowerKey)) {
      return "Duplicate header names found (header names are case-insensitive)";
    }
    seenLowerKeys.add(lowerKey);
  }

  return null;
}

// RFC 7230 compliant regex patterns
const HTTP_HEADER_NAME_PATTERN = /^[A-Za-z0-9!#$%&'*+\-.^_`|~]+$/;
const HTTP_HEADER_VALUE_PATTERN = /^[\x20-\x7E\t]*$/;

const EMPTY_JSON_STATES = ["", "{}", "{\n  \n}"] as const;

/**
 * HTTP header name validation following RFC 7230
 * Header names are case-insensitive and consist of ASCII letters, digits, and certain special characters
 */
const httpHeaderNameSchema = z
  .string()
  .min(1, "Header name cannot be empty")
  .regex(
    HTTP_HEADER_NAME_PATTERN,
    "Header name must only contain valid HTTP header characters (letters, numbers, and !#$%&'*+-.^_`|~)"
  );

/**
 * HTTP header value validation following RFC 7230
 * Header values can contain any visible ASCII characters and spaces/tabs
 */
const httpHeaderValueSchema = z
  .string()
  .refine(
    (value) => HTTP_HEADER_VALUE_PATTERN.test(value),
    "Header value must only contain visible ASCII characters"
  );

/**
 * Schema for HTTP headers as a key-value object
 */
// Note: Duplicate checking is handled in detectDuplicateKeys() before parsing
export const httpHeadersSchema = z
  .record(httpHeaderNameSchema, httpHeaderValueSchema)
  .describe("HTTP headers as key-value pairs");

/**
 * The type of HTTP headers
 */
export type HttpHeaders = z.infer<typeof httpHeadersSchema>;

/**
 * JSON Schema for HTTP headers (for JSONEditor validation)
 */
export const httpHeadersJSONSchema = z.toJSONSchema(httpHeadersSchema);

/**
 * Transform a string to HTTP headers schema.
 * Returns null for empty input, validated headers object for valid input.
 */
export const stringToHttpHeadersSchema = z.string().transform((input, ctx) => {
  const trimmed = input.trim();

  if ((EMPTY_JSON_STATES as readonly string[]).includes(trimmed)) {
    return null;
  }

  const duplicateError = detectDuplicateKeys(trimmed);
  if (duplicateError) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      message: duplicateError,
    });
    return z.NEVER;
  }

  try {
    const parsed = JSON.parse(trimmed);

    if (!isObject(parsed)) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: "Must be a valid JSON object",
      });
      return z.NEVER;
    }

    const result = httpHeadersSchema.safeParse(parsed);
    if (!result.success) {
      // In Zod v4, record key validation errors are wrapped in an
      // "invalid_key" issue with nested sub-issues containing the
      // original error. Extract the inner message for better UX.
      const issue = result.error.issues[0];
      const innerMessage =
        issue &&
        "issues" in issue &&
        Array.isArray(issue.issues) &&
        issue.issues[0]?.message;
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message:
          innerMessage || issue?.message || "Invalid HTTP headers format",
      });
      return z.NEVER;
    }

    return Object.keys(result.data).length > 0 ? result.data : null;
  } catch (_error) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      message: "Invalid JSON format",
    });
    return z.NEVER;
  }
});

/**
 * One HTTP header as edited in a form. `value` is either plaintext or a token
 * the server issued for the stored value, which is sent back unchanged.
 */
export const httpHeaderRowSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Enter a header name")
    .pipe(httpHeaderNameSchema),
  value: z
    .string()
    .min(1, "Enter a header value")
    .refine(
      (value) => isRedacted(value) || HTTP_HEADER_VALUE_PATTERN.test(value),
      "Header value must only contain visible ASCII characters"
    ),
});

export type HttpHeaderRow = z.infer<typeof httpHeaderRowSchema>;

/**
 * Whether a header row is still empty, like one the user added but has not
 * filled in. Empty rows carry no header and are dropped on save.
 */
export function isBlankHeaderRow(row: {
  name: string;
  value: string;
}): boolean {
  return row.name.trim() === "" && row.value === "";
}

/**
 * A list of HTTP headers whose names are unique, ignoring case as HTTP does.
 * Empty rows are allowed and dropped; a row with only a name or only a value
 * is an error. The duplicate is reported on the later row's name.
 */
export const httpHeaderRowsSchema = z
  .array(z.object({ name: z.string(), value: z.string() }))
  .superRefine((rows, ctx) => {
    const seenNames = new Set<string>();
    rows.forEach((row, index) => {
      if (isBlankHeaderRow(row)) {
        return;
      }
      const result = httpHeaderRowSchema.safeParse(row);
      if (!result.success) {
        for (const issue of result.error.issues) {
          ctx.addIssue({
            code: "custom",
            path: [index, ...issue.path],
            message: issue.message,
          });
        }
      }
      const lowercaseName = row.name.trim().toLowerCase();
      if (seenNames.has(lowercaseName)) {
        ctx.addIssue({
          code: "custom",
          path: [index, "name"],
          message:
            "Duplicate header names found (header names are case-insensitive)",
        });
      }
      seenNames.add(lowercaseName);
    });
  })
  .transform((rows) => rows.filter((row) => !isBlankHeaderRow(row)));
