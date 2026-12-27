import { act } from "react";
import { createRoot, type Root } from "react-dom/client";

import { CodeAuthoringFields } from "@phoenix/components/evaluators/CodeAuthoringFields";
import type { SandboxConfigOption } from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";

vi.mock("@phoenix/components/evaluators/CodeEvaluatorSourceEditor", () => ({
  CodeEvaluatorSourceEditor: () => null,
}));
vi.mock(
  "@phoenix/components/evaluators/CodeEvaluatorAnnotationSection",
  () => ({
    CodeEvaluatorAnnotationSection: () => null,
  })
);
vi.mock("@phoenix/contexts/EvaluatorContext", () => ({
  useEvaluatorStore: (
    selector: (state: {
      evaluatorMappingSource: { recordKind: "span" };
    }) => unknown
  ) => selector({ evaluatorMappingSource: { recordKind: "span" } }),
}));

const sandboxConfig: SandboxConfigOption = {
  id: "sandbox-1",
  name: "default-wasm-python",
  backendType: "WASM",
  providerLabel: "WASM",
  language: "PYTHON",
  timeout: 30,
  config: {
    envVars: [{ name: "API_KEY", secretKey: "api-key" }],
    internetAccess: { mode: "ALLOW" },
    dependencies: { packages: ["numpy"] },
  },
};

describe("CodeAuthoringFields", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  async function renderFields(selectedSandboxConfigId: string | null) {
    await act(async () =>
      root.render(
        <CodeAuthoringFields
          language="PYTHON"
          sandboxConfigs={[sandboxConfig]}
          selectedSandboxConfigId={selectedSandboxConfigId}
          onSandboxChange={vi.fn()}
          sourceCode=""
          onSourceCodeChange={vi.fn()}
        />
      )
    );
  }

  function readSandboxSettings() {
    return Array.from(container.querySelectorAll("li")).map((row) =>
      Array.from(row.children).map((cell) => cell.textContent)
    );
  }

  it("shows the selected sandbox's execution settings", async () => {
    await renderFields("sandbox-1");
    expect(container.textContent).toContain("Sandbox Config");
    expect(readSandboxSettings()).toEqual([
      ["Name", "default-wasm-python"],
      ["Timeout", "30 seconds"],
      ["Environment variables", "API_KEY"],
      ["Internet access", "allow"],
      ["Dependencies", "numpy"],
    ]);
  });

  it("asks for a sandbox when none is selected", async () => {
    await renderFields(null);
    expect(readSandboxSettings()).toEqual([]);
    expect(container.textContent).toContain(
      "Choose a sandbox to review its configured execution settings."
    );
  });
});
