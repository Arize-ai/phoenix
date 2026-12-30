import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import { MemoryRouter } from "react-router";
import { userEvent } from "storybook/test";

import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { ProjectEvaluatorActionMenu } from "@phoenix/pages/project/evaluators/ProjectEvaluatorActionMenu";
import type { EvaluatorKind } from "@phoenix/types";

vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useMutation: () => [vi.fn(), false],
  useRelayEnvironment: () => ({}),
}));
vi.mock("@phoenix/contexts/NotificationContext", () => ({
  useNotifySuccess: () => vi.fn(),
  useNotifyError: () => vi.fn(),
}));

describe("ProjectEvaluatorActionMenu duplicate actions", () => {
  let container: HTMLDivElement;
  let root: Root;
  const onDuplicate = vi.fn();
  beforeEach(() => {
    vi.clearAllMocks();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  async function openMenu(evaluatorKind: EvaluatorKind) {
    await act(async () =>
      root.render(
        <ThemeContext.Provider
          value={{
            theme: "light",
            themeMode: "light",
            systemTheme: "light",
            setThemeMode: vi.fn(),
          }}
        >
          <MemoryRouter>
            <ProjectEvaluatorActionMenu
              projectEvaluatorId="ProjectEvaluator:1"
              evaluatorKind={evaluatorKind}
              evaluatorName="correctness"
              onEdit={vi.fn()}
              onDuplicate={onDuplicate}
            />
          </MemoryRouter>
        </ThemeContext.Provider>
      )
    );
    await userEvent.click(
      container.querySelector<HTMLElement>('[aria-label="Evaluator actions"]')!
    );
  }
  const readItems = () =>
    [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].map(
      (item) => item.textContent
    );
  const clickItem = (text: string) =>
    userEvent.click(
      [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].find(
        (item) => item.textContent === text
      )!
    );

  it.each([
    {
      evaluatorKind: "LLM" as const,
      items: ["Edit", "Duplicate", "Duplicate as decision evaluator", "Delete"],
      otherKind: "DECISION",
      otherLabel: "Duplicate as decision evaluator",
    },
    {
      evaluatorKind: "DECISION" as const,
      items: ["Edit", "Duplicate", "Duplicate as LLM evaluator", "Delete"],
      otherKind: "LLM",
      otherLabel: "Duplicate as LLM evaluator",
    },
  ])(
    "offers to duplicate a $evaluatorKind evaluator as itself or as the other kind",
    async ({ evaluatorKind, items, otherKind, otherLabel }) => {
      await openMenu(evaluatorKind);
      expect(readItems()).toEqual(items);
      await clickItem(otherLabel);
      expect(onDuplicate).toHaveBeenCalledWith({
        projectEvaluatorId: "ProjectEvaluator:1",
        kind: otherKind,
      });

      await openMenu(evaluatorKind);
      await clickItem("Duplicate");
      expect(onDuplicate).toHaveBeenLastCalledWith({
        projectEvaluatorId: "ProjectEvaluator:1",
        kind: evaluatorKind,
      });
    }
  );

  it("offers no duplicate of a code evaluator", async () => {
    await openMenu("CODE");
    expect(readItems()).toEqual(["Edit", "Delete"]);
  });
});
