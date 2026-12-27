import { describe, expect, it } from "vitest";

import {
  type ContentCapture,
  getCodingAgentInstallCommand,
  getCodingAgentSessionCommand,
} from "../codingAgentInstallCommand";

const ALL_CONTENT: ContentCapture = {
  shouldLogPrompts: true,
  shouldLogToolDetails: true,
  shouldLogToolContent: true,
};

const NO_CONTENT: ContentCapture = {
  shouldLogPrompts: false,
  shouldLogToolDetails: false,
  shouldLogToolContent: false,
};

describe("getCodingAgentInstallCommand", () => {
  it("pipes the install script into bash with the settings on macOS and Linux", () => {
    expect(
      getCodingAgentInstallCommand({
        operatingSystem: "macos-linux",
        installerName: "claude",
        endpoint: "http://localhost:6006",
        apiKey: "<your-api-key>",
        contentCapture: ALL_CONTENT,
      })
    ).toBe(
      [
        "curl -sSL https://raw.githubusercontent.com/Arize-ai/coding-harness-tracing/main/install.sh | \\",
        "  ARIZE_BACKEND='phoenix' \\",
        "  PHOENIX_ENDPOINT='http://localhost:6006' \\",
        "  PHOENIX_API_KEY='<your-api-key>' \\",
        "  ARIZE_LOG_PROMPTS='true' \\",
        "  ARIZE_LOG_TOOL_DETAILS='true' \\",
        "  ARIZE_LOG_TOOL_CONTENT='true' \\",
        "  bash -s -- claude --non-interactive",
      ].join("\n")
    );
  });

  it("sets the settings in PowerShell and runs the batch installer on Windows", () => {
    expect(
      getCodingAgentInstallCommand({
        operatingSystem: "windows",
        installerName: "claude",
        endpoint: "http://localhost:6006",
        apiKey: "<your-api-key>",
        contentCapture: ALL_CONTENT,
      })
    ).toBe(
      [
        '$env:ARIZE_BACKEND = "phoenix"',
        '$env:PHOENIX_ENDPOINT = "http://localhost:6006"',
        '$env:PHOENIX_API_KEY = "<your-api-key>"',
        '$env:ARIZE_LOG_PROMPTS = "true"',
        '$env:ARIZE_LOG_TOOL_DETAILS = "true"',
        '$env:ARIZE_LOG_TOOL_CONTENT = "true"',
        "iwr -useb https://raw.githubusercontent.com/Arize-ai/coding-harness-tracing/main/install.bat -OutFile $env:TEMP\\install.bat",
        "& $env:TEMP\\install.bat claude --non-interactive",
      ].join("\n")
    );
  });

  it.each(["macos-linux", "windows"] as const)(
    "leaves out the API key when there is none on %s",
    (operatingSystem) => {
      const command = getCodingAgentInstallCommand({
        operatingSystem,
        installerName: "codex",
        endpoint: "https://phoenix.example.com",
        apiKey: null,
        contentCapture: ALL_CONTENT,
      });
      expect(command).not.toContain("PHOENIX_API_KEY");
      expect(command).toContain("https://phoenix.example.com");
      expect(command).toContain("codex --non-interactive");
    }
  );

  it.each(["macos-linux", "windows"] as const)(
    "passes a generated API key through on %s",
    (operatingSystem) => {
      const command = getCodingAgentInstallCommand({
        operatingSystem,
        installerName: "cursor",
        endpoint: "http://localhost:6006",
        apiKey: "generated-key",
        contentCapture: ALL_CONTENT,
      });
      expect(command).toMatch(/PHOENIX_API_KEY( = "|=')generated-key/);
    }
  );

  it.each([
    { flag: "shouldLogPrompts", variable: "ARIZE_LOG_PROMPTS" },
    { flag: "shouldLogToolDetails", variable: "ARIZE_LOG_TOOL_DETAILS" },
    { flag: "shouldLogToolContent", variable: "ARIZE_LOG_TOOL_CONTENT" },
  ] as const)("sets only $variable from $flag", ({ flag, variable }) => {
    const contentCapture: ContentCapture = { ...NO_CONTENT, [flag]: true };
    const unixCommand = getCodingAgentInstallCommand({
      operatingSystem: "macos-linux",
      installerName: "gemini",
      endpoint: "http://localhost:6006",
      apiKey: null,
      contentCapture,
    });
    const windowsCommand = getCodingAgentInstallCommand({
      operatingSystem: "windows",
      installerName: "gemini",
      endpoint: "http://localhost:6006",
      apiKey: null,
      contentCapture,
    });
    expect(unixCommand.match(/='true'/g)).toHaveLength(1);
    expect(unixCommand).toContain(`${variable}='true'`);
    expect(windowsCommand.match(/= "true"/g)).toHaveLength(1);
    expect(windowsCommand).toContain(`$env:${variable} = "true"`);
  });
});

describe("getCodingAgentSessionCommand", () => {
  it("sets the project for the session on macOS and Linux", () => {
    expect(
      getCodingAgentSessionCommand({
        operatingSystem: "macos-linux",
        command: 'claude -p "hello"',
        projectName: "default",
      })
    ).toBe(`PHOENIX_PROJECT='default' claude -p "hello"`);
  });

  it("sets the project before the session on Windows", () => {
    expect(
      getCodingAgentSessionCommand({
        operatingSystem: "windows",
        command: 'claude -p "hello"',
        projectName: "default",
      })
    ).toBe(`$env:PHOENIX_PROJECT = 'default'\nclaude -p "hello"`);
  });

  it("quotes a project name that holds quotes and shell characters", () => {
    const projectName = "it's $HOME";
    expect(
      getCodingAgentSessionCommand({
        operatingSystem: "macos-linux",
        command: "omp",
        projectName,
      })
    ).toBe(`PHOENIX_PROJECT='it'\\''s $HOME' omp`);
    expect(
      getCodingAgentSessionCommand({
        operatingSystem: "windows",
        command: "omp",
        projectName,
      })
    ).toBe(`$env:PHOENIX_PROJECT = 'it''s $HOME'\nomp`);
  });
});
