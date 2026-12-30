import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { fetchCanViewUsage } from "../fetchCanViewUsage";

vi.mock("@phoenix/RelayEnvironment", () => ({ default: {} }));

describe("fetchCanViewUsage", () => {
  it("allows everyone without asking for the viewer when authentication is disabled", async () => {
    const environment = createMockEnvironment();

    await expect(
      fetchCanViewUsage({ environment, isAuthenticationEnabled: false })
    ).resolves.toBe(true);
    expect(environment.mock.getAllOperations()).toHaveLength(0);
  });

  it.each([
    ["ADMIN", true],
    ["MEMBER", false],
    ["VIEWER", false],
  ])(
    "resolves %s to %s when authentication is enabled",
    async (roleName, canViewUsage) => {
      const environment = createMockEnvironment();
      const result = fetchCanViewUsage({
        environment,
        isAuthenticationEnabled: true,
      });
      environment.mock.resolveMostRecentOperation((operation) =>
        MockPayloadGenerator.generate(operation, {
          UserRole: () => ({ name: roleName }),
        })
      );

      await expect(result).resolves.toBe(canViewUsage);
    }
  );

  it("denies a signed-out viewer", async () => {
    const environment = createMockEnvironment();
    const result = fetchCanViewUsage({
      environment,
      isAuthenticationEnabled: true,
    });
    environment.mock.resolveMostRecentOperation({ data: { viewer: null } });

    await expect(result).resolves.toBe(false);
  });
});
