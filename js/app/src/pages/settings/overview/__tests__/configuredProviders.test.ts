import { listConfiguredProviders } from "../configuredProviders";

type BuiltInProvider = Parameters<
  typeof listConfiguredProviders
>[0]["builtInProviders"][number];

function createBuiltInProvider(
  overrides: Partial<BuiltInProvider> & Pick<BuiltInProvider, "key" | "name">
): BuiltInProvider {
  return { dependenciesInstalled: true, credentialsSet: false, ...overrides };
}

const CUSTOM_PROVIDER = {
  id: "custom-1",
  name: "Internal gateway",
  provider: "acme",
  sdk: "OPENAI",
} as const;

describe("listConfiguredProviders", () => {
  it("leaves out providers without credentials and ones that need none", () => {
    expect(
      listConfiguredProviders({
        builtInProviders: [
          createBuiltInProvider({ key: "OPENAI", name: "OpenAI" }),
          createBuiltInProvider({
            key: "OLLAMA",
            name: "Ollama",
            credentialsSet: true,
          }),
        ],
        customProviders: [],
        localCredentials: {},
      })
    ).toEqual({ configuredProviders: [], isBrowserOnly: false });
  });

  it("leaves out a provider whose dependencies are not installed", () => {
    const { configuredProviders } = listConfiguredProviders({
      builtInProviders: [
        createBuiltInProvider({
          key: "OPENAI",
          name: "OpenAI",
          credentialsSet: true,
          dependenciesInstalled: false,
        }),
      ],
      customProviders: [],
      localCredentials: {},
    });
    expect(configuredProviders).toEqual([]);
  });

  it("is browser only when every key is in this browser", () => {
    const { configuredProviders, isBrowserOnly } = listConfiguredProviders({
      builtInProviders: [
        createBuiltInProvider({ key: "OPENAI", name: "OpenAI" }),
      ],
      customProviders: [],
      localCredentials: { OPENAI: { OPENAI_API_KEY: "fake" } },
    });
    expect(configuredProviders.map(({ id }) => id)).toEqual(["OPENAI"]);
    expect(isBrowserOnly).toBe(true);
  });

  it("is not browser only when any provider has a server key", () => {
    const { configuredProviders, isBrowserOnly } = listConfiguredProviders({
      builtInProviders: [
        createBuiltInProvider({ key: "OPENAI", name: "OpenAI" }),
        createBuiltInProvider({
          key: "ANTHROPIC",
          name: "Anthropic",
          credentialsSet: true,
        }),
      ],
      customProviders: [],
      localCredentials: { OPENAI: { OPENAI_API_KEY: "fake" } },
    });
    expect(configuredProviders).toHaveLength(2);
    expect(isBrowserOnly).toBe(false);
  });

  it("counts custom providers, which every browser can use", () => {
    const { configuredProviders, isBrowserOnly } = listConfiguredProviders({
      builtInProviders: [
        createBuiltInProvider({ key: "OPENAI", name: "OpenAI" }),
      ],
      customProviders: [CUSTOM_PROVIDER],
      localCredentials: { OPENAI: { OPENAI_API_KEY: "fake" } },
    });
    expect(configuredProviders.map(({ name }) => name)).toEqual([
      "OpenAI",
      "Internal gateway",
    ]);
    expect(isBrowserOnly).toBe(false);
  });
});
