import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { AllEvaluatorsTable } from "@phoenix/pages/evaluators/all/AllEvaluatorsTable";

installTestMatchMedia();
installTestStorage();

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

describe("AllEvaluatorsTable", () => {
  it("shows N/A as a dataset evaluator's status", async () => {
    const environment = createMockEnvironment();
    environment.mock.queueOperationResolver((operation) =>
      MockPayloadGenerator.generate(operation, {
        ProjectEvaluatorConnection: () => ({ edges: [] }),
        DatasetEvaluatorConnection: () => ({
          edges: [
            {
              node: {
                id: "dataset-evaluator-1",
                name: "exact-match",
                createdAt: "2026-12-01T00:00:00Z",
                updatedAt: "2026-12-01T00:00:00Z",
                dataset: { id: "dataset-1", name: "golden" },
                evaluator: { kind: "CODE" },
              },
            },
          ],
        }),
      })
    );
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="dark">
            <PreferencesProvider>
              <MemoryRouter>
                <AllEvaluatorsTable
                  filter=""
                  sorting={[]}
                  onSortingChange={() => {}}
                />
              </MemoryRouter>
            </PreferencesProvider>
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });

    const row = Array.from(container.querySelectorAll("tbody tr")).find(
      (element) => element.textContent?.includes("exact-match")
    );
    expect(row?.querySelector("[data-quiet]")?.textContent).toBe("N/A");
  });
});
