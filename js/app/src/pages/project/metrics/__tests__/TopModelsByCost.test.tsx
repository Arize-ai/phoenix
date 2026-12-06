import { act, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { TopModelsByCost } from "../TopModelsByCost";

const TIME_RANGE = {
  start: new Date("2026-01-01T01:00:00.000Z"),
  end: new Date("2026-01-01T02:00:00.000Z"),
};

function render({
  tokenCountTotal,
  recordedCostTokens,
  costSummaryTokens = recordedCostTokens,
}: {
  tokenCountTotal: number;
  recordedCostTokens: number | null;
  costSummaryTokens?: number | null;
}) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })
  );
  const environment = createMockEnvironment();
  environment.mock.queueOperationResolver((operation) =>
    MockPayloadGenerator.generate(operation, {
      Node: () => ({ __typename: "Project" }),
      Project: () => ({
        topModelsByCost: [],
        costSummary: { total: { tokens: costSummaryTokens } },
        traceTokenCountTimeSeries: {
          data: [
            { totalTokenCount: null },
            { totalTokenCount: recordedCostTokens },
          ],
        },
      }),
      String: ({ name }) =>
        name === "tokenCountTotal" ? tokenCountTotal : undefined,
    })
  );
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);
  const renderTree = () => (
    <RelayEnvironmentProvider environment={environment}>
      <ThemeProvider>
        <TopModelsByCost projectId="p" timeRange={TIME_RANGE} />
      </ThemeProvider>
    </RelayEnvironmentProvider>
  );
  return { container, root, renderTree };
}

describe("TopModelsByCost empty state", () => {
  let root: Root | undefined;
  let container: HTMLDivElement | undefined;
  let renderTree: () => ReactElement;
  afterEach(() => {
    if (root) act(() => root?.unmount());
    container?.remove();
    vi.unstubAllGlobals();
  });

  it.each([
    {
      name: "unpriced LLM with a cost row",
      tokenCountTotal: 4200,
      recordedCostTokens: 4200,
    },
    {
      name: "unpriced embedding, excluded from the LLM counter",
      tokenCountTotal: 0,
      recordedCostTokens: 4200,
    },
    {
      name: "unpriced wrapper whose child has no token data",
      tokenCountTotal: 0,
      recordedCostTokens: 1200,
      costSummaryTokens: null,
    },
    {
      name: "LLM with token data but no cost row",
      tokenCountTotal: 1200,
      recordedCostTokens: null,
    },
  ])("points at pricing for $name", async ({ name: _name, ...usage }) => {
    ({ root, container, renderTree } = render(usage));
    await act(async () => {
      root!.render(renderTree());
    });
    expect(container!.textContent).toContain(
      "No cost data. Model pricing may not be configured."
    );
    expect(container!.textContent).not.toContain("No data in this time range");
  });

  it.each([null, 0])(
    "blames the time range with %s recorded tokens",
    async (tokens) => {
      ({ root, container, renderTree } = render({
        tokenCountTotal: 0,
        recordedCostTokens: tokens,
      }));
      await act(async () => {
        root!.render(renderTree());
      });
      expect(container!.textContent).toContain("No data in this time range");
    }
  );
});
