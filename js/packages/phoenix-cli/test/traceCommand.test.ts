import type { componentsV1 } from "@arizeai/phoenix-testing";
import { DEFAULT_MOCK_BASE_URL, HttpResponse } from "@arizeai/phoenix-testing";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createTraceCommand } from "../src/commands/trace";
import { ExitCode } from "../src/exitCodes";
import { http, setupMockPhoenixServer } from "./mockServer";
import { BASE_ARGS, captureCliOutput, mockProcessExit } from "./testUtils";

type Span = componentsV1["schemas"]["Span"];

const mock = setupMockPhoenixServer();

// A hex identifier is treated as a project ID directly, skipping the
// `/v1/projects/{project_identifier}` name-resolution round-trip.
const PROJECT_ID = "cafe0123";
const PROJECT_ARGS = ["--project", PROJECT_ID];

const TRACE_ID = "0123456789abcdef0123456789abcdef";

const ROOT_SPAN: Span = {
  id: "U3BhbjoxMjM=",
  name: "agent_run",
  context: { trace_id: TRACE_ID, span_id: "aaaa000000000001" },
  span_kind: "AGENT",
  parent_id: null,
  start_time: "2026-07-01T00:00:00.000Z",
  end_time: "2026-07-01T00:00:02.000Z",
  status_code: "OK",
  status_message: "",
  attributes: { "input.value": "hello", "output.value": "world" },
  events: [],
};

const CHILD_SPAN: Span = {
  id: "U3BhbjoxMjQ=",
  name: "chat_completion",
  context: { trace_id: TRACE_ID, span_id: "aaaa000000000002" },
  span_kind: "LLM",
  parent_id: "aaaa000000000001",
  start_time: "2026-07-01T00:00:00.500Z",
  end_time: "2026-07-01T00:00:01.500Z",
  status_code: "ERROR",
  status_message: "boom",
  attributes: {},
  events: [],
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe("trace list", () => {
  it("outputs traces built from pinned spans in raw mode and propagates request params", async () => {
    let capturedProjectIdentifier: string | undefined;
    let capturedQuery: URLSearchParams | undefined;
    mock.server.use(
      http.get(
        "/v1/projects/{project_identifier}/spans",
        ({ params, request, response }) => {
          capturedProjectIdentifier = params.project_identifier;
          capturedQuery = new URL(request.url).searchParams;
          return response(200).json({
            data: [ROOT_SPAN, CHILD_SPAN],
            next_cursor: null,
          });
        }
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      [
        "list",
        "--format",
        "raw",
        "--limit",
        "5",
        "--since",
        "2026-07-01T00:00:00Z",
        "--until",
        "2026-07-02T00:00:00Z",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    expect(capturedProjectIdentifier).toBe(PROJECT_ID);
    // trace list always pages spans at 1000 regardless of --limit; the
    // user-facing limit is applied to the assembled traces client-side.
    expect(capturedQuery?.get("limit")).toBe("1000");
    expect(capturedQuery?.get("start_time")).toBe("2026-07-01T00:00:00Z");
    expect(capturedQuery?.get("end_time")).toBe("2026-07-02T00:00:00Z");
    expect(capturedQuery?.get("cursor")).toBeNull();

    const output = io.stdout.mock.calls[0]?.[0];
    const traces = JSON.parse(String(output));
    expect(traces).toHaveLength(1);
    expect(traces[0].traceId).toBe(TRACE_ID);
    expect(traces[0].spans).toHaveLength(2);
    expect(traces[0].rootSpan.name).toBe("agent_run");
    // A single ERROR span marks the whole trace as ERROR
    expect(traces[0].status).toBe("ERROR");
    expect(traces[0].duration).toBe(2000);
  });

  it("exits FAILURE with an error on stderr when the server returns 404", async () => {
    mock.server.use(
      http.get("/v1/projects/{project_identifier}/spans", ({ response }) =>
        response(404).text("Project not found")
      )
    );
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await expect(
      createTraceCommand().parseAsync(
        ["list", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
        { from: "user" }
      )
    ).rejects.toThrow(`process.exit:${ExitCode.FAILURE}`);

    expect(exitSpy).toHaveBeenCalledWith(ExitCode.FAILURE);
    const stderrCall = io.stderr.mock.calls[0]?.[0];
    expect(String(stderrCall)).toContain("Error fetching traces");
  });

  it("exits NETWORK_ERROR when the request fails at the network level", async () => {
    mock.server.use(
      http.get("/v1/projects/{project_identifier}/spans", () =>
        HttpResponse.error()
      )
    );
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await expect(
      createTraceCommand().parseAsync(
        ["list", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
        { from: "user" }
      )
    ).rejects.toThrow(`process.exit:${ExitCode.NETWORK_ERROR}`);

    expect(exitSpy).toHaveBeenCalledWith(ExitCode.NETWORK_ERROR);
    expect(String(io.stderr.mock.calls[0]?.[0])).toContain(
      "Error fetching traces"
    );
  });

  it("completes end-to-end against the generated OpenAPI handlers", async () => {
    // No pinned handlers: every response comes from the schema-generated
    // mocks, proving the OpenAPI-derived data satisfies trace assembly.
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await createTraceCommand().parseAsync(
      [
        "list",
        "--format",
        "raw",
        "--limit",
        "1",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    expect(exitSpy).not.toHaveBeenCalled();
    const output = io.stdout.mock.calls[0]?.[0];
    const parsed = JSON.parse(String(output));
    expect(Array.isArray(parsed)).toBe(true);
    expect(parsed.length).toBeLessThanOrEqual(1);
    for (const trace of parsed) {
      expect(typeof trace.traceId).toBe("string");
    }
  });

  it.each([
    { format: "raw", expected: ["[]"] },
    { format: "json", expected: ["[]"] },
    { format: "pretty", expected: [] },
  ])(
    "writes $expected to stdout in $format mode when no traces match",
    async ({ format, expected }) => {
      mock.server.use(
        http.get("/v1/projects/{project_identifier}/spans", ({ response }) =>
          response(200).json({ data: [], next_cursor: null })
        )
      );
      const io = captureCliOutput();
      const exitSpy = mockProcessExit();

      await createTraceCommand().parseAsync(
        ["list", "--format", format, ...PROJECT_ARGS, ...BASE_ARGS],
        { from: "user" }
      );

      expect(exitSpy).not.toHaveBeenCalled();
      expect(io.stdout.mock.calls.map((call) => String(call[0]))).toEqual(
        expected
      );
    }
  );
});

describe("trace list --error / --no-error", () => {
  const ERRORED_TRACE_ID = "0123456789abcdef0123456789abcdef";
  const OTHER_TRACE_ID = "fedcba9876543210fedcba9876543210";

  // Spans for a trace the server did not return; the spans handler only
  // serves spans for the trace IDs it is asked for, so this trace must never
  // reach the output.
  const OTHER_TRACE_ROOT: Span = {
    ...ROOT_SPAN,
    id: "U3BhbjoyMDA=",
    name: "other_run",
    context: { trace_id: OTHER_TRACE_ID, span_id: "bbbb000000000001" },
  };

  function traceData(traceId: string): componentsV1["schemas"]["TraceData"] {
    return {
      id: `trace-${traceId}`,
      trace_id: traceId,
      project_id: PROJECT_ID,
      start_time: "2026-07-01T00:00:00.000Z",
      end_time: "2026-07-01T00:00:02.000Z",
    };
  }

  /** The capability guard in getTraces reads this endpoint. */
  function serverVersionHandler(version: string) {
    return http.get("/arize_phoenix_version", ({ response }) =>
      response.untyped(new Response(version, { status: 200 }))
    );
  }

  /**
   * Serve `returnedTraceIds` from the traces list endpoint and the matching
   * spans from the spans endpoint, recording every request made to each.
   */
  function useTraceAndSpanHandlers(returnedTraceIds: string[]) {
    const tracesQueries: URLSearchParams[] = [];
    const spansQueries: URLSearchParams[] = [];
    mock.server.use(
      serverVersionHandler("20.12.0"),
      http.get(
        "/v1/projects/{project_identifier}/traces",
        ({ request, response }) => {
          tracesQueries.push(new URL(request.url).searchParams);
          return response(200).json({
            data: returnedTraceIds.map(traceData),
            next_cursor: null,
          });
        }
      ),
      http.get(
        "/v1/projects/{project_identifier}/spans",
        ({ request, response }) => {
          const query = new URL(request.url).searchParams;
          spansQueries.push(query);
          const requested = query.getAll("trace_id");
          return response(200).json({
            data: [ROOT_SPAN, CHILD_SPAN, OTHER_TRACE_ROOT].filter((span) =>
              requested.includes(span.context.trace_id)
            ),
            next_cursor: null,
          });
        }
      )
    );
    return { tracesQueries, spansQueries };
  }

  it("--error asks the server for errored traces and fetches only their spans", async () => {
    const { tracesQueries, spansQueries } = useTraceAndSpanHandlers([
      ERRORED_TRACE_ID,
    ]);
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      [
        "list",
        "--error",
        "--format",
        "raw",
        "--limit",
        "5",
        "--since",
        "2026-07-01T00:00:00Z",
        "--until",
        "2026-07-02T00:00:00Z",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    expect(tracesQueries).toHaveLength(1);
    expect(tracesQueries[0]?.get("filter")).toBe("error_count > 0");
    expect(tracesQueries[0]?.get("limit")).toBe("5");
    expect(tracesQueries[0]?.get("start_time")).toBe("2026-07-01T00:00:00Z");
    expect(tracesQueries[0]?.get("end_time")).toBe("2026-07-02T00:00:00Z");
    expect(tracesQueries[0]?.get("sort")).toBe("start_time");
    expect(tracesQueries[0]?.get("order")).toBe("desc");

    expect(spansQueries).toHaveLength(1);
    expect(spansQueries[0]?.getAll("trace_id")).toEqual([ERRORED_TRACE_ID]);

    const traces = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(traces).toHaveLength(1);
    expect(traces[0].traceId).toBe(ERRORED_TRACE_ID);
    expect(traces[0].status).toBe("ERROR");
    expect(traces[0].spans).toHaveLength(2);
  });

  it("--no-error asks the server for traces with no errored spans", async () => {
    const { tracesQueries, spansQueries } = useTraceAndSpanHandlers([
      OTHER_TRACE_ID,
    ]);
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      ["list", "--no-error", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
      { from: "user" }
    );

    expect(tracesQueries[0]?.get("filter")).toBe("error_count == 0");
    expect(spansQueries[0]?.getAll("trace_id")).toEqual([OTHER_TRACE_ID]);

    const traces = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(traces.map((trace: { traceId: string }) => trace.traceId)).toEqual([
      OTHER_TRACE_ID,
    ]);
  });

  it("does not request spans when no traces match", async () => {
    const { tracesQueries, spansQueries } = useTraceAndSpanHandlers([]);
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await createTraceCommand().parseAsync(
      ["list", "--error", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
      { from: "user" }
    );

    expect(exitSpy).not.toHaveBeenCalled();
    expect(tracesQueries).toHaveLength(1);
    expect(spansQueries).toHaveLength(0);
    expect(io.stdout.mock.calls.map((call) => String(call[0]))).toEqual(["[]"]);
  });

  it.each([
    { flag: "--error", expected: "Fetching last 5 errored trace(s)..." },
    { flag: "--no-error", expected: "Fetching last 5 error-free trace(s)..." },
  ])(
    "says which filter is applied in progress for $flag",
    async ({ flag, expected }) => {
      useTraceAndSpanHandlers([ERRORED_TRACE_ID]);
      const io = captureCliOutput();

      await createTraceCommand().parseAsync(
        [
          "list",
          flag,
          "--limit",
          "5",
          "--format",
          "raw",
          ...PROJECT_ARGS,
          "--endpoint",
          DEFAULT_MOCK_BASE_URL,
        ],
        { from: "user" }
      );

      expect(io.stderr.mock.calls.map((call) => String(call[0]))).toContain(
        expected
      );
    }
  );

  it("pages through traces, caps each page at 1000, and fetches spans in batches of 50", async () => {
    // 1500 errored traces on the server; --limit 1200 needs two pages.
    const allTraceIds = Array.from({ length: 1500 }, (_, index) =>
      index.toString(16).padStart(32, "0")
    );
    const tracesQueries: URLSearchParams[] = [];
    const spansQueries: URLSearchParams[] = [];
    mock.server.use(
      serverVersionHandler("20.12.0"),
      http.get(
        "/v1/projects/{project_identifier}/traces",
        ({ request, response }) => {
          const query = new URL(request.url).searchParams;
          tracesQueries.push(query);
          const pageLimit = Number(query.get("limit"));
          if (pageLimit > 1000) {
            // The live server rejects limits above 1000.
            return response.untyped(new Response(null, { status: 422 }));
          }
          const start = Number(query.get("cursor") ?? 0);
          const end = Math.min(start + pageLimit, allTraceIds.length);
          return response(200).json({
            data: allTraceIds.slice(start, end).map(traceData),
            next_cursor: end < allTraceIds.length ? String(end) : null,
          });
        }
      ),
      http.get(
        "/v1/projects/{project_identifier}/spans",
        ({ request, response }) => {
          const query = new URL(request.url).searchParams;
          spansQueries.push(query);
          return response(200).json({
            data: query.getAll("trace_id").map((traceId, index) => ({
              ...ROOT_SPAN,
              id: `span-${traceId}`,
              context: {
                trace_id: traceId,
                span_id: index.toString(16).padStart(16, "0"),
              },
            })),
            next_cursor: null,
          });
        }
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      [
        "list",
        "--error",
        "--limit",
        "1200",
        "--format",
        "raw",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    // Two pages: a full page of 1000, then the 200 still needed. The loop
    // stops at --limit even though the server has another page.
    expect(
      tracesQueries.map((query) => [query.get("limit"), query.get("cursor")])
    ).toEqual([
      ["1000", null],
      ["200", "1000"],
    ]);
    // Spans are fetched for every matched trace, at most 50 IDs per request.
    const requestedTraceIds = spansQueries.flatMap((query) =>
      query.getAll("trace_id")
    );
    expect(spansQueries).toHaveLength(24);
    expect(
      spansQueries.every((query) => query.getAll("trace_id").length <= 50)
    ).toBe(true);
    expect(new Set(requestedTraceIds)).toEqual(
      new Set(allTraceIds.slice(0, 1200))
    );
    const traces = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(traces).toHaveLength(1200);
  });

  it("does not call the traces endpoint when neither flag is passed", async () => {
    const { tracesQueries, spansQueries } = useTraceAndSpanHandlers([]);
    captureCliOutput();

    await createTraceCommand().parseAsync(
      ["list", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
      { from: "user" }
    );

    expect(tracesQueries).toHaveLength(0);
    expect(spansQueries).toHaveLength(1);
    expect(spansQueries[0]?.getAll("trace_id")).toEqual([]);
  });

  it("rejects --error and --no-error together as INVALID_ARGUMENT before any request", async () => {
    const { tracesQueries, spansQueries } = useTraceAndSpanHandlers([
      ERRORED_TRACE_ID,
    ]);
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await expect(
      createTraceCommand().parseAsync(
        [
          "list",
          "--error",
          "--no-error",
          "--format",
          "raw",
          ...PROJECT_ARGS,
          ...BASE_ARGS,
        ],
        { from: "user" }
      )
    ).rejects.toThrow(`process.exit:${ExitCode.INVALID_ARGUMENT}`);

    expect(exitSpy).toHaveBeenCalledWith(ExitCode.INVALID_ARGUMENT);
    expect(String(io.stderr.mock.calls[0]?.[0])).toContain(
      "mutually exclusive"
    );
    expect(tracesQueries).toHaveLength(0);
    expect(spansQueries).toHaveLength(0);
  });

  it("fails with an upgrade message on a server older than 20.12.0", async () => {
    const { tracesQueries } = useTraceAndSpanHandlers([ERRORED_TRACE_ID]);
    mock.server.use(serverVersionHandler("20.11.0"));
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await expect(
      createTraceCommand().parseAsync(
        ["list", "--error", "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
        { from: "user" }
      )
    ).rejects.toThrow(`process.exit:${ExitCode.FAILURE}`);

    expect(exitSpy).toHaveBeenCalledWith(ExitCode.FAILURE);
    expect(String(io.stderr.mock.calls[0]?.[0])).toContain(
      "requires Phoenix server >= 20.12.0"
    );
    // An older server would ignore the unknown `filter` parameter and return
    // unfiltered traces, so the request must not be sent at all.
    expect(tracesQueries).toHaveLength(0);
  });
});

describe("trace get", () => {
  it("outputs the assembled trace as a bare object in raw mode", async () => {
    mock.server.use(
      http.get("/v1/projects/{project_identifier}/spans", ({ response }) =>
        response(200).json({
          data: [ROOT_SPAN, CHILD_SPAN],
          next_cursor: null,
        })
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      ["get", TRACE_ID, "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
      { from: "user" }
    );

    const output = io.stdout.mock.calls[0]?.[0];
    const trace = JSON.parse(String(output));
    expect(Array.isArray(trace)).toBe(false);
    expect(trace.traceId).toBe(TRACE_ID);
    expect(trace.spans).toHaveLength(2);
    expect(trace.spans.map((span: Span) => span.name)).toEqual([
      "agent_run",
      "chat_completion",
    ]);
  });

  it("matches traces by trace ID prefix", async () => {
    mock.server.use(
      http.get("/v1/projects/{project_identifier}/spans", ({ response }) =>
        response(200).json({
          data: [ROOT_SPAN, CHILD_SPAN],
          next_cursor: null,
        })
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      [
        "get",
        TRACE_ID.slice(0, 8),
        "--format",
        "raw",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    const trace = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(trace.traceId).toBe(TRACE_ID);
  });

  it("keeps paging after a match so spans on later pages are not dropped", async () => {
    const spansQueries: URLSearchParams[] = [];
    mock.server.use(
      http.get(
        "/v1/projects/{project_identifier}/spans",
        ({ request, response }) => {
          const query = new URL(request.url).searchParams;
          spansQueries.push(query);
          if (!query.get("cursor")) {
            return response(200).json({
              data: [ROOT_SPAN],
              next_cursor: "page-2",
            });
          }
          return response(200).json({
            data: [CHILD_SPAN],
            next_cursor: null,
          });
        }
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      ["get", TRACE_ID, "--format", "raw", ...PROJECT_ARGS, ...BASE_ARGS],
      { from: "user" }
    );

    expect(spansQueries).toHaveLength(2);
    // A full trace ID is filtered on the server on every page.
    expect(spansQueries.map((query) => query.getAll("trace_id"))).toEqual([
      [TRACE_ID],
      [TRACE_ID],
    ]);
    expect(spansQueries[1]?.get("cursor")).toBe("page-2");

    const trace = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(trace.spans.map((span: Span) => span.name)).toEqual([
      "agent_run",
      "chat_completion",
    ]);
  });

  it("keeps paging for a trace ID prefix and filters client-side", async () => {
    const otherSpan: Span = {
      ...ROOT_SPAN,
      id: "U3BhbjoyMDE=",
      name: "other_run",
      context: {
        trace_id: "fedcba9876543210fedcba9876543210",
        span_id: "bbbb000000000001",
      },
    };
    const spansQueries: URLSearchParams[] = [];
    mock.server.use(
      http.get(
        "/v1/projects/{project_identifier}/spans",
        ({ request, response }) => {
          const query = new URL(request.url).searchParams;
          spansQueries.push(query);
          if (!query.get("cursor")) {
            return response(200).json({
              data: [ROOT_SPAN, otherSpan],
              next_cursor: "page-2",
            });
          }
          return response(200).json({
            data: [CHILD_SPAN],
            next_cursor: null,
          });
        }
      )
    );
    const io = captureCliOutput();

    await createTraceCommand().parseAsync(
      [
        "get",
        TRACE_ID.slice(0, 8),
        "--format",
        "raw",
        ...PROJECT_ARGS,
        ...BASE_ARGS,
      ],
      { from: "user" }
    );

    expect(spansQueries).toHaveLength(2);
    // A prefix cannot be filtered on the server.
    expect(spansQueries.map((query) => query.getAll("trace_id"))).toEqual([
      [],
      [],
    ]);

    const trace = JSON.parse(String(io.stdout.mock.calls[0]?.[0]));
    expect(trace.traceId).toBe(TRACE_ID);
    expect(trace.spans.map((span: Span) => span.name)).toEqual([
      "agent_run",
      "chat_completion",
    ]);
  });

  it("exits FAILURE with 'Trace not found' when no spans match", async () => {
    mock.server.use(
      http.get("/v1/projects/{project_identifier}/spans", ({ response }) =>
        response(200).json({ data: [], next_cursor: null })
      )
    );
    const io = captureCliOutput();
    const exitSpy = mockProcessExit();

    await expect(
      createTraceCommand().parseAsync(
        [
          "get",
          "ffffffffffffffff",
          "--format",
          "raw",
          ...PROJECT_ARGS,
          ...BASE_ARGS,
        ],
        { from: "user" }
      )
    ).rejects.toThrow(`process.exit:${ExitCode.FAILURE}`);

    expect(exitSpy).toHaveBeenCalledWith(ExitCode.FAILURE);
    expect(String(io.stderr.mock.calls[0]?.[0])).toContain(
      "Trace not found: ffffffffffffffff"
    );
  });
});
