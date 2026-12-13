import Mustache from "mustache";

import type { Variables } from "../prompts/sdks/types";
import type { TextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import { asTextPart } from "../schemas/llm/phoenixPrompt/messagePartSchemas";
import type { PromptChatMessage, PromptTemplateFormat } from "../types/prompts";
import { assertUnreachable } from "./assertUnreachable";

function disableHtmlEscape(value: unknown): string {
  return String(value);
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
      typeof message.content === "string"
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
      return (text: string) =>
        Mustache.render(text, variables, {}, { escape: disableHtmlEscape });
    case "F_STRING": {
      const replacements: [RegExp, string][] = Object.entries(variables).map(
        ([key, value]) => [
          new RegExp(`(?<!\\{)\\{\\s*${key}\\s*\\}(?!\\})`, "g"),
          value == null ? "" : String(value),
        ]
      );
      return (text: string) => applyReplacements({ text, replacements });
    }
    case "NONE":
      return (text: string) => text;
    default:
      return assertUnreachable(format);
  }
}

function applyReplacements({
  text,
  replacements,
}: {
  text: string;
  replacements: [RegExp, string][];
}): string {
  let formattedText = text;
  for (const [pattern, replacement] of replacements) {
    formattedText = formattedText.replaceAll(pattern, () => replacement);
  }
  return formattedText;
}
