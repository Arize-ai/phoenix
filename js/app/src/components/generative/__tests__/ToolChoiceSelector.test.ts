import { describe, expect, it } from "vitest";

import { ModelProviders } from "@phoenix/constants/generativeConstants";

import { isSupportedToolChoiceProvider } from "../ToolChoiceSelector";

// TypeSafe serves decision models only, which take no tools.
const DECISION_ONLY_PROVIDERS: ReadonlySet<ModelProvider> = new Set([
  "TYPESAFE",
]);

const CHAT_PROVIDERS = (Object.keys(ModelProviders) as ModelProvider[]).filter(
  (provider) => !DECISION_ONLY_PROVIDERS.has(provider)
);

describe("isSupportedToolChoiceProvider", () => {
  // The playground hides the Tools card for any provider this returns false for.
  it.each(CHAT_PROVIDERS)("supports tool choice for %s", (provider) => {
    expect(isSupportedToolChoiceProvider(provider)).toBe(true);
  });
});
