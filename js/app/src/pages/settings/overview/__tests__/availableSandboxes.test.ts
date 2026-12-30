import { listAvailableSandboxes } from "../availableSandboxes";

describe("listAvailableSandboxes", () => {
  it("lists only sandboxes that are enabled and available", () => {
    const sandboxes = listAvailableSandboxes({
      providers: [
        { backendType: "WASM", enabled: true },
        { backendType: "DENO", enabled: false },
        { backendType: "E2B", enabled: true },
      ],
      backends: [
        { backendType: "WASM", status: "AVAILABLE" },
        { backendType: "DENO", status: "AVAILABLE" },
        { backendType: "E2B", status: "MISSING_CREDENTIALS" },
      ],
    });
    expect(sandboxes.map(({ backendType }) => backendType)).toEqual(["WASM"]);
  });
});
