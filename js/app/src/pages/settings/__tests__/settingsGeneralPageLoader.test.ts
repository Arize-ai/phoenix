import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { settingsGeneralPageLoader } from "../settingsGeneralPageLoader";

const relay = vi.hoisted(() => ({ environment: null as unknown }));

vi.mock("@phoenix/RelayEnvironment", () => ({
  get default() {
    return relay.environment;
  },
}));

const originalConfig = window.Config;

afterEach(() => {
  window.Config = originalConfig;
});

/**
 * Runs the loader as a viewer and lists the card queries it sends.
 */
async function listSentCardQueries({
  roleName,
  config,
}: {
  /** Null when authentication is disabled. */
  roleName: string | null;
  config?: Partial<Window["Config"]>;
}) {
  const environment = createMockEnvironment();
  relay.environment = environment;
  window.Config = {
    ...originalConfig,
    authenticationEnabled: roleName !== null,
    agentAssistantDisabled: false,
    ...config,
  };
  const { queryRefs } = settingsGeneralPageLoader();
  if (roleName !== null) {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        UserRole: () => ({ name: roleName }),
      })
    );
  }
  await Promise.all(Object.values(queryRefs));
  return environment.mock
    .getAllOperations()
    .map(({ request }) =>
      request.node.operation.name.replace("OverviewCardQuery", "")
    );
}

const USAGE_QUERIES = ["Database", "Spans", "DefaultRetention"];

describe("settingsGeneralPageLoader", () => {
  it.each([
    {
      roleName: "ADMIN",
      names: [
        ...USAGE_QUERIES,
        "AIProviders",
        "Assistant",
        "Sandboxes",
        "Users",
        "APIKeys",
      ],
    },
    {
      roleName: "MEMBER",
      names: ["AIProviders", "Assistant", "Sandboxes"],
    },
    { roleName: "VIEWER", names: ["AIProviders", "Assistant"] },
    {
      roleName: null,
      names: [...USAGE_QUERIES, "AIProviders", "Assistant", "Sandboxes"],
    },
  ])("sends $roleName only the queries of visible cards", async (testCase) => {
    const names = await listSentCardQueries(testCase);
    expect(names).toEqual(testCase.names);
  });

  it("sends nothing for an assistant the deployment turns off", async () => {
    const names = await listSentCardQueries({
      roleName: "MEMBER",
      config: { agentAssistantDisabled: true },
    });
    expect(names).toEqual(["AIProviders", "Sandboxes"]);
  });

  it("fails each card without an unhandled rejection when the role doesn't load", async () => {
    const environment = createMockEnvironment();
    relay.environment = environment;
    window.Config = { ...originalConfig, authenticationEnabled: true };
    const unhandledReasons: unknown[] = [];
    const recordReason = (reason: unknown) => {
      unhandledReasons.push(reason);
    };
    process.on("unhandledRejection", recordReason);
    try {
      const { queryRefs } = settingsGeneralPageLoader();
      environment.mock.rejectMostRecentOperation(new Error("offline"));
      // Node reports unhandled rejections once the microtasks are done.
      await new Promise((resolve) => setTimeout(resolve, 0));
      expect(unhandledReasons).toEqual([]);
      await expect(queryRefs.providers).rejects.toThrow("offline");
    } finally {
      process.off("unhandledRejection", recordReason);
    }
  });
});
