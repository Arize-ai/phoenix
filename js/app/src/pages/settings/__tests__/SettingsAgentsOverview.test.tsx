import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AgentContext } from "@phoenix/contexts/AgentContext";
import { useIsAdminOrAuthDisabled } from "@phoenix/contexts/ViewerContext";
import { createAgentStore } from "@phoenix/store/agentStore";

import { SettingsAgentsOverview } from "../SettingsAgentsOverview";

vi.mock("@phoenix/contexts/ViewerContext", async () => ({
  ...(await vi.importActual<object>("@phoenix/contexts/ViewerContext")),
  useIsAdminOrAuthDisabled: vi.fn(),
}));

describe("SettingsAgentsOverview diagrams summary", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    localStorage.clear();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  function renderOverview({
    isAdmin,
    excalidrawEnabled,
  }: {
    isAdmin: boolean;
    excalidrawEnabled: boolean;
  }) {
    vi.mocked(useIsAdminOrAuthDisabled).mockReturnValue(isAdmin);
    const store = createAgentStore({});
    store.setState({
      agentsConfig: {
        ...store.getState().agentsConfig,
        excalidrawServerEnabled: true,
        excalidrawEnabled,
      },
    });
    act(() => {
      root.render(
        <MemoryRouter>
          <AgentContext.Provider value={store}>
            <SettingsAgentsOverview />
          </AgentContext.Provider>
        </MemoryRouter>
      );
    });
    return container.textContent ?? "";
  }

  it("tells an admin that diagrams are off", () => {
    expect(
      renderOverview({ isAdmin: true, excalidrawEnabled: false })
    ).toContain("Diagrams off");
  });

  it("doesn't mention diagrams to a non-admin while they are off", () => {
    expect(
      renderOverview({ isAdmin: false, excalidrawEnabled: false })
    ).not.toContain("Diagrams");
  });

  it("tells a non-admin that diagrams are on", () => {
    expect(
      renderOverview({ isAdmin: false, excalidrawEnabled: true })
    ).toContain("Diagrams on");
  });
});
