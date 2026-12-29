import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ExitCode, getExitCodeForError } from "../src/exitCodes";
import {
  createPxiProgram,
  resolveModelSelection,
  resolvePxiRuntimeOptions,
} from "../src/pxi/options";

describe("PXI options", () => {
  let originalEnv: NodeJS.ProcessEnv;
  let tmpDir: string;

  beforeEach(() => {
    originalEnv = { ...process.env };

    delete process.env.PHOENIX_HOST;
    delete process.env.PHOENIX_PROJECT;
    delete process.env.PHOENIX_PROJECT_NAME;
    delete process.env.PHOENIX_API_KEY;
    delete process.env.PHOENIX_CLIENT_HEADERS;

    // Redirect XDG_CONFIG_HOME so profile resolution stays isolated from
    // the developer's real ~/.px/settings.json.
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "phoenix-pxi-options-"));
    process.env.XDG_CONFIG_HOME = tmpDir;
  });

  afterEach(() => {
    process.env = originalEnv;
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });

  it("exposes pxi-specific help", () => {
    const help = createPxiProgram().helpInformation();

    expect(help).toContain("Usage: pxi");
    expect(help).toContain("--enable-web-access");
    expect(help).toContain("--custom-provider-id");
    expect(help).toContain("--skip-model-preflight");
  });

  it("defaults to the browser PXI model", () => {
    const selection = resolveModelSelection({});

    expect(selection).toEqual({
      providerType: "builtin",
      provider: "ANTHROPIC",
      modelName: "claude-opus-5",
    });
  });

  it("accepts built-in providers case-insensitively", () => {
    const selection = resolveModelSelection({
      provider: "anthropic",
      model: "claude-opus-4-6",
    });

    expect(selection).toEqual({
      providerType: "builtin",
      provider: "ANTHROPIC",
      modelName: "claude-opus-4-6",
    });
  });

  it("accepts MiniMax as a built-in provider", () => {
    const selection = resolveModelSelection({
      provider: "minimax",
      model: "MiniMax-M3",
    });

    expect(selection).toEqual({
      providerType: "builtin",
      provider: "MINIMAX",
      modelName: "MiniMax-M3",
    });
  });

  it("accepts OpenRouter as a built-in provider", () => {
    const selection = resolveModelSelection({
      provider: "openrouter",
      model: "openai/gpt-5.2",
    });

    expect(selection).toEqual({
      providerType: "builtin",
      provider: "OPENROUTER",
      modelName: "openai/gpt-5.2",
    });
  });

  it("rejects invalid providers with an actionable error", () => {
    expect(() => resolveModelSelection({ provider: "BAD" })).toThrow(
      "Invalid value for --provider: BAD. Expected one of:"
    );
    try {
      resolveModelSelection({ provider: "BAD" });
    } catch (error) {
      expect(getExitCodeForError(error)).toBe(ExitCode.INVALID_ARGUMENT);
    }
  });

  it("explains why a decision-only provider cannot run PXI", () => {
    expect(() => resolveModelSelection({ provider: "typesafe" })).toThrow(
      "Invalid value for --provider: typesafe. TypeSafe offers decision models only and cannot run PXI, which needs a chat model. Expected one of:"
    );
  });

  it("requires --model for custom providers", () => {
    expect(() =>
      resolveModelSelection({ customProviderId: "provider-1" })
    ).toThrow(
      "Missing required flag --model when --custom-provider-id is provided"
    );
  });

  it("does not require a project", () => {
    const options = resolvePxiRuntimeOptions({
      cliOptions: { endpoint: "http://localhost:6006" },
      sessionId: "session-1",
    });

    expect(options.config.project).toBeUndefined();
    expect(options.sessionId).toBe("session-1");
  });

  it("defaults model preflight to enabled", () => {
    const options = resolvePxiRuntimeOptions({
      cliOptions: { endpoint: "http://localhost:6006" },
      sessionId: "session-1",
    });

    expect(options.skipModelPreflight).toBe(false);
    expect(options.hasExplicitModelSelection).toBe(false);
  });

  it("records whether model flags were explicitly provided", () => {
    const options = resolvePxiRuntimeOptions({
      cliOptions: {
        endpoint: "http://localhost:6006",
        model: "claude-opus-4-6",
      },
      sessionId: "session-1",
    });

    expect(options.hasExplicitModelSelection).toBe(true);
  });

  it("supports skipping model preflight", () => {
    const options = resolvePxiRuntimeOptions({
      cliOptions: {
        endpoint: "http://localhost:6006",
        skipModelPreflight: true,
      },
      sessionId: "session-1",
    });

    expect(options.skipModelPreflight).toBe(true);
  });
});
