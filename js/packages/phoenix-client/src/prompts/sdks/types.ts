import type { PromptVersion } from "../../types/prompts";
import type { SUPPORTED_SDKS } from "./constants";

/**
 * Variables to pass to the prompt
 *
 * Mustache templates read nested values with dotted names, such as
 * `{{ input.query }}` for `{ input: { query: "hello" } }`, and iterate arrays
 * in sections. Other values are converted to strings.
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
