import { describe, expect, it } from "vitest";

import { ModelProviders } from "@phoenix/constants/generativeConstants";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

describe("isModelProvider", () => {
  // ModelProviders is typed Record<ModelProvider, string>, so the compiler
  // forces it to list every provider. Tying the guard to it means a new
  // provider added to the enum but forgotten in isModelProvider fails here.
  it("recognizes every known model provider", () => {
    for (const provider of Object.keys(ModelProviders)) {
      expect(isModelProvider(provider)).toBe(true);
    }
  });

  it("rejects an unknown provider string", () => {
    expect(isModelProvider("NOT_A_PROVIDER")).toBe(false);
  });
});
