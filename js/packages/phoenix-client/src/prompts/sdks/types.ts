import type { PromptVersion } from "../../types/prompts";
import type { SUPPORTED_SDKS } from "./constants";

/**
 * Variables to pass to the prompt.
 *
 * Supports primitive values, objects with custom `toString()`, and nested
 * objects or arrays for Mustache dotted-name lookups and sections.
 */
export type Variables = Record<string, unknown>;

/**
 * Base parameters for an SDK conversion function
 */
export type toSDKParamsBase<PromptVariables extends Variables = Variables> = {
  /**
   * The Phoenix prompt to convert
   */
  prompt: PromptVersion;
  /**
   * The variables to use in the prompt
   */
  variables?: PromptVariables;
};

/**
 * Supported SDK conversion targets for prompt conversion
 */
export type SupportedSDK = (typeof SUPPORTED_SDKS)[number];
