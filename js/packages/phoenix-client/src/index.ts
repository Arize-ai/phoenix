export {
  createClient,
  type componentsV1,
  type operationsV1,
  type PhoenixClient,
  type PhoenixClientOptions,
  type pathsV1,
  type Types,
} from "./client";
export { createAuthFetch, type AuthFetchOptions } from "./authFetch";
export { HttpError, type ProblemDetail } from "./errors";
export {
  AGENT_SESSION_CHAT,
  AGENT_SESSION_COMPACT,
  AGENT_SESSION_CREATE,
  AGENT_SESSION_GET,
  AGENT_SESSION_LIST,
  AGENT_SESSION_MESSAGES,
  AGENT_SESSION_PATCH,
  AGENT_SESSION_TOOL_OUTPUTS,
} from "./constants/serverRequirements";
export { ensureServerCapability } from "./utils/serverVersionUtils";
export type { SemanticVersion } from "./types/semver";
export type {
  CapabilityRequirement,
  ParameterRequirement,
  RouteRequirement,
} from "./types/serverRequirements";
