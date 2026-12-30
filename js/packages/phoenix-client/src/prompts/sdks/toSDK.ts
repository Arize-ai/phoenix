import invariant from "tiny-invariant";

import { assertUnreachable } from "../../utils/assertUnreachable";
import { toAI } from "./toAI";
import { toAnthropic } from "./toAnthropic";
import { toOpenAI } from "./toOpenAI";
import type { SupportedSDK, toSDKParamsBase, Variables } from "./types";

/**
 * Parameters for an SDK conversion function
 *
 * @example
 * ```ts
 * const params: SDKParams<"openai"> = { ... }
 * toOpenAI(params)
 * ```
 */
export type SDKParams<SDK extends SupportedSDK> = Parameters<
  (typeof PROVIDER_TO_SDK)[SDK]
>[number] extends toSDKParamsBase
  ? Parameters<(typeof PROVIDER_TO_SDK)[SDK]>[number]
  : never;

/**
 * Map of SDK names to their corresponding conversion functions
 */
export const PROVIDER_TO_SDK = {
  openai: toOpenAI,
  anthropic: toAnthropic,
  ai: toAI,
};

/**
 * Get the conversion function for a specific SDK name
 */
const getTargetSDK = <SDK extends SupportedSDK>(sdk: SDK) => {
  switch (sdk) {
    case "openai":
      return PROVIDER_TO_SDK.openai;
    case "anthropic":
      return PROVIDER_TO_SDK.anthropic;
    case "ai":
      return PROVIDER_TO_SDK.ai;
    default:
      return assertUnreachable(sdk);
  }
};

/**
 * Parameters specific to the toSDK function
 */
export type ToSDKParams<
  SDK extends SupportedSDK,
  PromptVariables extends Variables = Variables,
> = {
  /**
   * String representing the SDK to convert to
   */
  sdk: SDK;
  /**
   * Optional variables to format the prompt with
   * Keys are the variable names, values are the variable values
   * The variable format is determined via prompt.template_format
   */
  variables?: PromptVariables;
};

/**
 * Convert a Phoenix prompt to a specific SDK's parameters
 *
 * @example quickstart
 * ```ts
 * // Get a prompt from Phoenix, use it via openai sdk
 * const prompt = await getPrompt({ prompt: { name: "my-prompt" } });
 * const openaiParams = toSDK({ sdk: "openai", prompt });
 * const response = await openai.chat.completions.create(openaiParams);
 * ```
 *
 * @example type safety
 * ```ts
 * // Enforce variable types via Generic argument
 * const prompt = await getPrompt({ prompt: { name: "my-prompt" } });
 * const openaiParams = toSDK<"openai", { name: string }>({ sdk: "openai", prompt, variables: { name: "John" } });
 * ```
 *
 * @param params - The parameters to convert a prompt to an SDK's parameters
 * @returns The SDK's parameters
 * @throws {PromptTemplateFormatError} If the prompt template can't be rendered
 * with `variables`, such as when a variable the template reads is missing
 */
export const toSDK = <
  SDK extends SupportedSDK,
  PromptVariables extends Variables = Variables,
>({
  sdk: _sdk,
  ...rest
}: ToSDKParams<SDK, PromptVariables> & SDKParams<SDK>) => {
  const sdk = getTargetSDK(_sdk);
  invariant(sdk, `No SDK found for provider ${_sdk}`);
  return sdk<PromptVariables>(rest) as ReturnType<
    (typeof PROVIDER_TO_SDK)[SDK]
  >;
};
