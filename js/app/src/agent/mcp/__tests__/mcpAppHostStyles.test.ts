import { describe, expect, it } from "vitest";

import { getMcpAppStyleVariables } from "../mcpAppHostStyles";

describe("getMcpAppStyleVariables", () => {
  it("sends the resolved value of each Phoenix token the app can use", () => {
    const tokenValues: Partial<Record<string, string>> = {
      "--global-text-color-900": " rgb(240, 240, 240)",
      "--global-border-color-default": "rgb(60, 63, 70)",
      "--global-rounding-medium": "8px",
    };

    const styleVariables = getMcpAppStyleVariables({
      getTokenValue: (token) => tokenValues[token] ?? "",
    });

    expect(styleVariables).toEqual({
      "--color-text-primary": "rgb(240, 240, 240)",
      "--color-border-primary": "rgb(60, 63, 70)",
      "--border-radius-md": "8px",
    });
  });
});
