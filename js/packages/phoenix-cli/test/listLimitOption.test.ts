import { HttpResponse, http as rawHttp } from "@arizeai/phoenix-testing";
import type { Command } from "commander";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createAnnotationConfigCommand } from "../src/commands/annotationConfig";
import { createDatasetCommand } from "../src/commands/dataset";
import { createExperimentCommand } from "../src/commands/experiment";
import { createProjectCommand } from "../src/commands/project";
import { createPromptCommand } from "../src/commands/prompt";
import { ExitCode } from "../src/exitCodes";
import { setupMockPhoenixServer } from "./mockServer";
import { BASE_ARGS, captureCliOutput, mockProcessExit } from "./testUtils";

const mock = setupMockPhoenixServer();

const requestedUrls: string[] = [];

beforeEach(() => {
  requestedUrls.length = 0;
  // Answer every request with an empty last page so a command that skips
  // validation finishes (and fails the assertions below) instead of paging
  // through the generated handlers' never-ending cursors.
  mock.server.use(
    rawHttp.all("*", ({ request }) => {
      requestedUrls.push(request.url);
      return HttpResponse.json({ data: [], next_cursor: null });
    })
  );
});

afterEach(() => {
  vi.restoreAllMocks();
});

const COMMANDS: Array<{
  name: string;
  create: () => Command;
  args: string[];
}> = [
  { name: "dataset list", create: createDatasetCommand, args: ["list"] },
  { name: "prompt list", create: createPromptCommand, args: ["list"] },
  {
    name: "experiment list",
    create: createExperimentCommand,
    args: ["list", "--dataset", "my-dataset"],
  },
  {
    name: "annotation-config list",
    create: createAnnotationConfigCommand,
    args: ["list"],
  },
  { name: "project list", create: createProjectCommand, args: ["list"] },
  {
    name: "project get",
    create: createProjectCommand,
    args: ["get", "my-project"],
  },
];

describe.each(COMMANDS)("$name --limit", ({ create, args }) => {
  it.each(["abc", "0", "-3", "2.5", ""])(
    "rejects --limit %j with INVALID_ARGUMENT before making a request",
    async (limit) => {
      const io = captureCliOutput();
      const exitSpy = mockProcessExit();

      await expect(
        create().parseAsync(
          [...args, "--limit", limit, "--format", "raw", ...BASE_ARGS],
          { from: "user" }
        )
      ).rejects.toThrow(`process.exit:${ExitCode.INVALID_ARGUMENT}`);

      expect(exitSpy).toHaveBeenCalledWith(ExitCode.INVALID_ARGUMENT);
      expect(String(io.stderr.mock.calls[0]?.[0])).toContain(
        "--limit must be a positive integer"
      );
      expect(requestedUrls).toEqual([]);
    }
  );
});
