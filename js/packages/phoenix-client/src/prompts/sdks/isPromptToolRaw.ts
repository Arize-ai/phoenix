import type { PromptTool, PromptToolRaw } from "../../types/prompts";

export function isPromptToolRaw(tool: PromptTool): tool is PromptToolRaw {
  return tool.type === "raw";
}
