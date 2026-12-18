import { describe, expect, it } from "vitest";

import { BASE_URL } from "@phoenix/config";

import { HOSTED_PHOENIX_URL } from "../../hosting";
import { getPhoenixConnection } from "../environmentVariables";

describe("getPhoenixConnection", () => {
  it("sends no API key when auth is off and the deployment isn't hosted", () => {
    expect(
      getPhoenixConnection({
        isAuthEnabled: false,
        isHosted: false,
        apiKey: "generated-key",
      })
    ).toEqual({ endpoint: BASE_URL, apiKey: null });
  });

  it("sends the generated key, or a placeholder, when auth is on", () => {
    expect(
      getPhoenixConnection({
        isAuthEnabled: true,
        isHosted: false,
        apiKey: "generated-key",
      })
    ).toEqual({ endpoint: BASE_URL, apiKey: "generated-key" });
    expect(
      getPhoenixConnection({ isAuthEnabled: true, isHosted: false })
    ).toEqual({ endpoint: BASE_URL, apiKey: "<your-api-key>" });
  });

  it("uses the hosted endpoint and a key when hosted, even with auth off", () => {
    expect(
      getPhoenixConnection({ isAuthEnabled: false, isHosted: true })
    ).toEqual({ endpoint: HOSTED_PHOENIX_URL, apiKey: "<your-api-key>" });
  });
});
