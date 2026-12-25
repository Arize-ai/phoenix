import Mustache from "mustache";

import type { Variables } from "../prompts/sdks/types";
import type { TextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import { asTextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import type { PromptChatMessage, PromptTemplateFormat } from "../types/prompts";
import { assertUnreachable } from "./assertUnreachable";

/**
 * An error for a prompt template that can't be rendered with the given
 * variables, such as a missing variable or an unclosed section
 */
export class PromptTemplateFormatError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PromptTemplateFormatError";
  }
}

/**
 * Format a list of prompt messages
 *
 * @param format - The format of the prompt message variables, e.g. MUSTACHE, F_STRING, NONE
 * @param promptMessages - The prompt messages to format
 * @param variables - The variables to use in the formatting
 * @returns The formatted prompt messages
 */
export function formatPromptMessages(
  format: PromptTemplateFormat,
  promptMessages: PromptChatMessage[],
  variables: Variables = {}
) {
  const formatText = buildTextFormatter({ format, variables });
  return promptMessages.map((message) => ({
    ...message,
    content:
      typeof message.content == "string"
        ? formatText(message.content)
        : message.content.map((content) => {
            const textPart = asTextPart(content);
            if (textPart) {
              return {
                ...textPart,
                text: formatText(textPart.text),
              } satisfies TextPart;
            }
            return content;
          }),
  }));
}

function buildTextFormatter({
  format,
  variables,
}: {
  format: PromptTemplateFormat;
  variables: Variables;
}): (text: string) => string {
  switch (format) {
    case "MUSTACHE":
      return (text) => renderMustache({ template: text, variables });
    case "F_STRING": {
      const variableNames = Object.keys(variables);
      if (variableNames.length === 0) {
        return (text) => text;
      }
      // One pass over the template, so a placeholder inside a variable's
      // value is kept as text instead of being filled by a later variable
      const placeholderPattern = new RegExp(
        `(?<!\\{)\\{\\s*(${variableNames.map(escapeRegExp).join("|")})\\s*\\}(?!\\})`,
        "g"
      );
      return (text) =>
        text.replace(placeholderPattern, (_placeholder, variableName: string) =>
          String(variables[variableName])
        );
    }
    case "NONE":
      return (text) => text;
    default:
      return assertUnreachable(format);
  }
}

/**
 * Render a Mustache template the way the Phoenix server does: no HTML
 * escaping, empty partials, and an error for a missing top-level variable
 */
function renderMustache({
  template,
  variables,
}: {
  template: string;
  variables: Variables;
}): string {
  let rootVariableNames: string[];
  try {
    rootVariableNames = listMustacheRootVariableNames(template);
  } catch (error) {
    throw new PromptTemplateFormatError(
      error instanceof Error ? error.message : String(error)
    );
  }
  const missingVariableNames = rootVariableNames.filter(
    (variableName) => !Object.hasOwn(variables, variableName)
  );
  if (missingVariableNames.length > 0) {
    throw new PromptTemplateFormatError(
      `Missing template variable(s): ${[...new Set(missingVariableNames)].join(", ")}`
    );
  }
  return Mustache.render(
    template,
    toMustacheData(variables),
    renderEmptyPartial,
    { escape: insertValueUnescaped }
  );
}

/**
 * Copy a variable as plain data, replacing any other object with its string
 *
 * mustache.js runs getters and calls functions that a dotted name reaches.
 * Other users can edit prompt templates on the server, so a template must not
 * reach the caller's objects.
 */
function toMustacheData(value: unknown): unknown {
  if (
    value === null ||
    value === undefined ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map(toMustacheData);
  }
  if (isPlainObject(value)) {
    const data: Record<string, unknown> = Object.create(null);
    // A copy has no prototype, so it needs its own conversion to text. A
    // symbol key keeps the conversion out of reach of template names.
    Object.defineProperty(data, Symbol.toPrimitive, {
      value: renderPlainObjectAsText,
    });
    for (const [key, descriptor] of Object.entries(
      Object.getOwnPropertyDescriptors(value)
    )) {
      if (descriptor.enumerable && "value" in descriptor) {
        data[key] = toMustacheData(descriptor.value);
      }
    }
    return data;
  }
  return String(value);
}

function renderPlainObjectAsText(): string {
  return "[object Object]";
}

function isPlainObject(value: unknown): value is object {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

/**
 * Tags inside a section are skipped, because they can resolve from the
 * section's value
 */
function listMustacheRootVariableNames(template: string): string[] {
  return Mustache.parse(template)
    .filter(([tokenType]) => MUSTACHE_VARIABLE_TOKEN_TYPES.has(tokenType))
    .map(([, tagKey]) => tagKey.split(".")[0] ?? tagKey)
    .filter((variableName) => variableName !== "" && variableName !== ".");
}

/** mustache.js token types for variable, unescaped, section, and inverted-section tags */
const MUSTACHE_VARIABLE_TOKEN_TYPES = new Set(["name", "&", "#", "^"]);

/** Resolve every partial to nothing, so a template can't pull in other text */
function renderEmptyPartial(): undefined {
  return undefined;
}

function insertValueUnescaped(value: unknown): string {
  return String(value);
}

/** Escape a variable name so it matches itself literally in a RegExp */
function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
