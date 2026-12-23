// TODO: Pull from GenerativeProviderKey in gql schema
declare type ModelProvider =
  | "OPENAI"
  | "AZURE_OPENAI"
  | "ANTHROPIC"
  | "GOOGLE"
  | "DEEPSEEK"
  | "XAI"
  | "OLLAMA"
  | "AWS"
  | "CEREBRAS"
  | "FIREWORKS"
  | "GROQ"
  | "MOONSHOT"
  | "MINIMAX"
  | "PERPLEXITY"
  | "TOGETHER"
  | "ZAI"
  | "META"
  | "OPENROUTER"
  | "TYPESAFE";

/**
 * The kind of model an instance runs: a chat (LLM) model or a decision model.
 * Mirrors the `ModelType` GraphQL enum.
 */
declare type ModelType = "CHAT" | "DECISION";

/**
 * The role of a chat message
 */
declare type ChatMessageRole = "user" | "system" | "ai" | "tool";

/**
 * OpenAI/Azure API type for built-in provider: Chat Completions or Responses.
 */
declare type OpenAIApiType = "CHAT_COMPLETIONS" | "RESPONSES";

/**
 * The tool picking mechanism for an LLM
 * Either "auto", "required", "none", or a specific tool
 * @see https://platform.openai.com/docs/api-reference/chat/create#chat-create-tool_choice
 */
declare type ToolChoice =
  | "auto"
  | "required"
  | "none"
  | { type: "function"; function: { name: string } };

/**
 * A credential for a model provider
 * E.x. { envVarName: "OPENAI_API_KEY", isRequired: true }
 */
type ModelProviderCredentialConfig = {
  envVarName: string;
  isRequired: boolean;
};
