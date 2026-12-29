import {
  getAssistantModelProblem,
  getChatRetentionSummary,
  getTraceRecordingText,
  listAvailableAssistantTools,
} from "../assistantSummaries";

describe("listAvailableAssistantTools", () => {
  it.each([
    { personal: false, workspace: false, enabled: true, tools: [] },
    { personal: true, workspace: false, enabled: true, tools: ["github"] },
    { personal: false, workspace: true, enabled: true, tools: ["github"] },
    { personal: true, workspace: true, enabled: false, tools: [] },
  ])(
    "lists $tools with GitHub enabled $enabled, a personal token $personal and a workspace token $workspace",
    ({ personal, workspace, enabled, tools }) => {
      expect(
        listAvailableAssistantTools({
          isWebSearchOn: false,
          isSubagentsOn: false,
          agentsConfig: {
            githubEnabled: enabled,
            githubWorkspaceTokenConfigured: workspace,
          },
          hasPersonalGitHubToken: personal,
        })
      ).toEqual(tools);
    }
  );
});

describe("getAssistantModelProblem", () => {
  it.each([
    { key: "OPENAI", credentialsSet: true, installed: true, problem: null },
    {
      key: "OPENAI",
      credentialsSet: false,
      installed: true,
      problem: "no key",
    },
    { key: "AWS", credentialsSet: false, installed: true, problem: null },
    {
      key: "OPENAI",
      credentialsSet: true,
      installed: false,
      problem: "unavailable",
    },
  ])(
    "is $problem for $key with a server key $credentialsSet and its client installed $installed",
    ({ key, credentialsSet, installed, problem }) => {
      expect(
        getAssistantModelProblem({
          builtInProvider: {
            key,
            credentialsSet,
            dependenciesInstalled: installed,
          },
          customProviderId: null,
          savedCustomProviderIds: [],
        })
      ).toBe(problem);
    }
  );

  it("is unavailable for a built-in provider the server doesn't offer", () => {
    expect(
      getAssistantModelProblem({
        builtInProvider: undefined,
        customProviderId: null,
        savedCustomProviderIds: [],
      })
    ).toBe("unavailable");
  });

  it.each([
    { savedCustomProviderIds: ["custom-1"], problem: null },
    { savedCustomProviderIds: [], problem: "unavailable" },
  ])(
    "is $problem for a custom provider when $savedCustomProviderIds are saved",
    ({ savedCustomProviderIds, problem }) => {
      expect(
        getAssistantModelProblem({
          builtInProvider: undefined,
          customProviderId: "custom-1",
          savedCustomProviderIds,
        })
      ).toBe(problem);
    }
  );
});

describe("getTraceRecordingText", () => {
  it.each([
    { saved: false, exported: false, collector: true, text: "Off" },
    { saved: true, exported: false, collector: true, text: "Saved" },
    { saved: false, exported: true, collector: true, text: "Exported" },
    { saved: true, exported: true, collector: true, text: "Saved & exported" },
    { saved: true, exported: true, collector: false, text: "Saved" },
    { saved: false, exported: true, collector: false, text: "Off" },
  ])(
    "is $text when saved $saved, exported $exported and collector $collector",
    ({ saved, exported, collector, text }) => {
      expect(
        getTraceRecordingText({
          recording: { ingestTraces: saved, exportRemoteTraces: exported },
          isRemoteCollectorConfigured: collector,
        })
      ).toBe(text);
    }
  );
});

describe("getChatRetentionSummary", () => {
  it.each([
    { days: null, count: null, expected: { value: "Infinite" } },
    { days: 30, count: null, expected: { value: "30 days" } },
    {
      days: null,
      count: 50,
      expected: { value: "50 chats", qualifier: "per user" },
    },
    {
      days: 30,
      count: 50,
      expected: { value: "30 days", qualifier: "or 50 chats per user" },
    },
    {
      days: 1,
      count: 1,
      expected: { value: "1 day", qualifier: "or 1 chat per user" },
    },
  ])("summarizes $days days and $count chats", ({ days, count, expected }) => {
    expect(
      getChatRetentionSummary({
        sessionRetentionMaxIdleDays: days,
        sessionRetentionMaxCountPerUser: count,
      })
    ).toEqual(expected);
  });
});
