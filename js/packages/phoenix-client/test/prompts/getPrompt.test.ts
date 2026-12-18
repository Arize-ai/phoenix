import { createHttp } from "@arizeai/phoenix-testing";
import { createMockServer, type Server } from "@arizeai/phoenix-testing/node";
import {
  afterAll,
  afterEach,
  beforeAll,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { getPrompt } from "../../src/prompts";
import { createTestClient } from "../testUtils";

const http = createHttp();

const PROMPT_ID = "UHJvbXB0OjE=";

const latestVersionBody = {
  data: {
    id: "UHJvbXB0VmVyc2lvbjoy",
    prompt_id: PROMPT_ID,
    prompt_name: "my-prompt",
    version_number: 2,
    description: "second version",
    model_provider: "OPENAI",
    model_name: "gpt-4o",
    template_type: "CHAT",
    template_format: "MUSTACHE",
    invocation_parameters: { type: "openai", openai: {} },
    template: {
      type: "chat",
      messages: [{ role: "user", content: "{{ question }}" }],
    },
    created_at: "2026-01-01T00:00:00Z",
  },
};

let server: Server;

beforeAll(async () => {
  server = await createMockServer();
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => {
  server.resetHandlers();
  vi.restoreAllMocks();
});

afterAll(() => {
  server.close();
});

/**
 * Register a handler for the latest prompt version endpoint that records the
 * `{prompt_identifier}` the client interpolated into the request path.
 */
function stubLatestVersion(captured: { identifier?: string }) {
  server.use(
    http.get(
      "/v1/prompts/{prompt_identifier}/latest",
      ({ params, response }) => {
        captured.identifier = params.prompt_identifier;
        return response(200).json(latestVersionBody);
      }
    )
  );
}

describe("getPrompt", () => {
  it("fetches the latest version of the prompt selected by prompt id", async () => {
    const captured: { identifier?: string } = {};
    stubLatestVersion(captured);

    const promptVersion = await getPrompt({
      client: createTestClient(),
      prompt: { promptId: PROMPT_ID },
    });

    expect(captured.identifier).toBe(PROMPT_ID);
    expect(promptVersion?.version_number).toBe(2);
  });

  it("fetches the latest version of the prompt selected by name", async () => {
    const captured: { identifier?: string } = {};
    stubLatestVersion(captured);

    const promptVersion = await getPrompt({
      client: createTestClient(),
      prompt: { name: "my-prompt" },
    });

    expect(captured.identifier).toBe("my-prompt");
    expect(promptVersion?.version_number).toBe(2);
  });

  it("returns null when the prompt id does not exist", async () => {
    const consoleError = vi
      .spyOn(console, "error")
      .mockImplementation(() => {});
    server.use(
      http.get("/v1/prompts/{prompt_identifier}/latest", ({ response }) =>
        response.untyped(
          new Response("Prompt version not found", { status: 404 })
        )
      )
    );

    const promptVersion = await getPrompt({
      client: createTestClient(),
      prompt: { promptId: PROMPT_ID },
    });

    expect(promptVersion).toBeNull();
    expect(consoleError).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "HttpError",
        status: 404,
        url: expect.stringContaining(encodeURIComponent(PROMPT_ID)),
      })
    );
  });
});
