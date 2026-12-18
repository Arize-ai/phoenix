import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { AllEvaluatorsTable } from "@phoenix/pages/evaluators/all/AllEvaluatorsTable";

const { duplicateDialog } = vi.hoisted(() => ({
  duplicateDialog: {
    onEvaluatorCreated: null as ((datasetEvaluatorId: string) => void) | null,
  },
}));
// Stands in for the duplicate form: the test only needs its created callback.
vi.mock(
  "@phoenix/components/dataset/DuplicateDatasetEvaluatorSlideover",
  () => ({
    DuplicateDatasetEvaluatorSlideover: ({
      onEvaluatorCreated,
    }: {
      onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
    }) => {
      duplicateDialog.onEvaluatorCreated = onEvaluatorCreated ?? null;
      return null;
    },
  })
);

installTestMatchMedia();
installTestStorage();

const DATASET_EVALUATOR = {
  id: "dataset-evaluator-1",
  name: "exact-match",
  createdAt: "2026-12-01T00:00:00Z",
  updatedAt: "2026-12-01T00:00:00Z",
  dataset: { id: "dataset-1", name: "golden" },
};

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
              node: { ...DATASET_EVALUATOR, evaluator: { kind: "CODE" } },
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

  it("refetches the list and the evaluator counts once a dataset evaluator's duplicate is created", async () => {
    const environment = createMockEnvironment();
    environment.mock.queueOperationResolver((operation) =>
      MockPayloadGenerator.generate(operation, {
        ProjectEvaluatorConnection: () => ({ edges: [] }),
        DatasetEvaluatorConnection: () => ({
          edges: [
            { node: { ...DATASET_EVALUATOR, evaluator: { kind: "LLM" } } },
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
    await userEvent.click(
      container.querySelector<HTMLElement>('[aria-label="Evaluator actions"]')!
    );
    await userEvent.click(
      [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].find(
        (item) => item.textContent === "Duplicate"
      )!
    );
    const execute = vi.spyOn(environment, "execute");
    await act(async () => {});
    execute.mockClear();
    await act(async () =>
      duplicateDialog.onEvaluatorCreated?.("dataset-evaluator-2")
    );
    expect(
      execute.mock.calls.map(
        ([{ operation }]) => operation.request.node.params.name
      )
    ).toEqual(
      expect.arrayContaining([
        "refetchEvaluatorCountsQuery",
        "AllEvaluatorsTableQuery",
      ])
    );
  });
});
