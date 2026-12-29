import { createHttp } from "@arizeai/phoenix-testing";
import { createMockServer, type Server } from "@arizeai/phoenix-testing/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import { createClient, HttpError } from "../src";
import { createTestClient } from "./testUtils";

const http = createHttp();

let server: Server;

beforeAll(async () => {
  server = await createMockServer();
  server.listen({ onUnhandledRequest: "error" });
});

afterEach(() => {
  server.resetHandlers();
});

afterAll(() => {
  server.close();
});

describe("non-2xx responses", () => {
  it("throw an HttpError carrying the status, so callers can branch on it", async () => {
    server.use(
      http.get("/v1/projects", ({ response }) =>
        response.untyped(
          new Response(JSON.stringify({ detail: "unauthorized" }), {
            status: 401,
            statusText: "Unauthorized",
            headers: { "content-type": "application/json" },
          })
        )
      )
    );

    const error = await createTestClient()
      .GET("/v1/projects")
      .catch((e: unknown) => e);

    expect(error).toBeInstanceOf(HttpError);
    expect(error).toMatchObject({ status: 401, statusText: "Unauthorized" });
    expect((error as HttpError).response.status).toBe(401);
    expect((error as HttpError).message).toContain("401 Unauthorized");
  });
});

describe("getServerVersion", () => {
  // Custom transports (e.g. OAuth token refresh) must cover version checks.
  it("fetches the version via the configured fetch", async () => {
    const urls: string[] = [];
    const client = createClient({
      getEnvironmentOptions: () => ({}),
      options: {
        baseUrl: "http://phoenix.test",
        fetch: async (input: Request) => {
          urls.push(input.url);
          return new Response("20.1.2");
        },
      },
    });

    await expect(client.getServerVersion()).resolves.toEqual([20, 1, 2]);
    expect(urls).toEqual(["http://phoenix.test/arize_phoenix_version"]);
  });

  it.each([
    ["a Headers instance", new Headers({ authorization: "Bearer key" })],
    [
      "an array of tuples",
      [["authorization", "Bearer key"]] as [string, string][],
    ],
  ])("sends configured headers given as %s", async (_name, headers) => {
    const authorizations: (string | null)[] = [];
    const client = createClient({
      getEnvironmentOptions: () => ({}),
      options: {
        baseUrl: "http://phoenix.test",
        headers,
        fetch: async (input: Request) => {
          authorizations.push(input.headers.get("authorization"));
          return new Response("20.1.2");
        },
      },
    });

    await expect(client.getServerVersion()).resolves.toEqual([20, 1, 2]);
    expect(authorizations).toEqual(["Bearer key"]);
  });
});
