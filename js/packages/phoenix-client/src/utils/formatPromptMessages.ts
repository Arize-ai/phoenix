import Mustache from "mustache";

import type { Variables } from "../prompts/sdks/types";
import type { TextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import { asTextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import type { PromptChatMessage, PromptTemplateFormat } from "../types/prompts";
import { assertUnreachable } from "./assertUnreachable";

/**
 * An error for a prompt template that can't be rendered with the given
 * variables, such as a missing variable or an unclosed section
 *
 * The SDK converters rethrow it instead of returning `null`, because only the
 * caller can fix the template or the variables.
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

/**
 * Build a function that formats one piece of prompt text
 * @param params - the formatting parameters
 * @param params.format - the template format of the prompt
 * @param params.variables - the variables to use in the formatting
 * @returns A function that formats text in the given template format
 */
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
      const replacements = Object.entries(variables).map(
        ([key, value]) =>
          [
            new RegExp(`(?<!\\{)\\{\\s*${key}\\s*\\}(?!\\})`, "g"),
            String(value),
          ] satisfies [RegExp, string]
      );
      return (text) => applyReplacements(text, replacements);
    }
    case "NONE":
      return (text) => text;
    default:
      return assertUnreachable(format);
  }
}

/**
 * Render a Mustache template the way the Phoenix server does
 *
 * Dotted names such as `{{ input.query }}` read nested values, and sections,
 * inverted sections, and comments follow the Mustache spec. Values are
 * inserted as they are, with no HTML escaping, and a value that contains
 * `{{...}}` is never rendered as a template. Every partial, such as
 * `{{> name}}`, renders as an empty string.
 *
 * @param params - the rendering parameters
 * @param params.template - the Mustache template to render
 * @param params.variables - the variables to render the template with
 * @returns The rendered text
 * @throws {PromptTemplateFormatError} If a top-level tag reads a variable
 * that isn't in `variables`, or if the template has an unclosed or mismatched
 * section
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
  return Mustache.render(template, variables, renderEmptyPartial, {
    escape: insertValueUnescaped,
  });
}

/**
 * List the variables that a Mustache template's top-level tags read
 *
 * A dotted tag such as `{{ input.query }}` reads the variable `input`. Tags
 * inside a section are left out, because Mustache can resolve them from the
 * section's value.
 */
function listMustacheRootVariableNames(template: string): string[] {
  return Mustache.parse(template)
    .filter(([tokenType]) => MUSTACHE_VARIABLE_TOKEN_TYPES.has(tokenType))
    .map(([, tagKey]) => tagKey.split(".")[0] ?? tagKey)
    .filter((variableName) => variableName !== "" && variableName !== ".");
}

/**
 * Token types of Mustache tags that read a variable: escaped and unescaped
 * variable tags, sections, and inverted sections
 */
const MUSTACHE_VARIABLE_TOKEN_TYPES = new Set(["name", "&", "#", "^"]);

/**
 * Resolve every partial to nothing, so a template can't pull in other text
 */
function renderEmptyPartial(): undefined {
  return undefined;
}

function insertValueUnescaped(value: string): string {
  return value;
}

/**
 * Apply a list of replacements to a string
 * @param text - The text to apply the replacements to
 * @param replacements - The replacements to apply
 * @returns The text with the replacements applied
 */
function applyReplacements(
  text: string,
  replacements: [RegExp, string][]
): string {
  let newText = text;
  for (const [key, value] of replacements) {
    newText = newText.replaceAll(key, () => value);
  }
  return newText;
}
