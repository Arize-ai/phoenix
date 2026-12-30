import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";

import type { OverviewCardProps } from "../OverviewCard";
import { OverviewCard } from "../OverviewCard";

vi.mock("@phoenix/utils/reportClientError", () => ({
  reportClientError: vi.fn(),
}));

describe("OverviewCard", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.restoreAllMocks();
  });

  it("recovers from a failed load when the page is opened again", async () => {
    // The boundary logs the failure that this test causes.
    vi.spyOn(console, "error").mockImplementation(() => {});
    let isOffline = true;
    const renderSummary: OverviewCardProps["renderSummary"] = (render) => {
      if (isOffline) {
        throw new Error("offline");
      }
      return render({ value: "5", nextStep: "Add" });
    };
    function SummaryReader({
      render,
    }: {
      render: Parameters<OverviewCardProps["renderSummary"]>[0];
    }) {
      return renderSummary(render);
    }
    const router = createMemoryRouter(
      [
        {
          path: "/settings/general",
          element: (
            <OverviewCard
              name="AI Providers"
              icon={null}
              to="/settings/providers"
              linkLabel="Manage"
              renderSummary={(render) => <SummaryReader render={render} />}
            />
          ),
        },
      ],
      { initialEntries: ["/settings/general"] }
    );
    await act(async () => root.render(<RouterProvider router={router} />));
    expect(container.textContent).toContain("couldn’t load");
    expect(container.querySelector("a")?.textContent).toContain(
      "Manage: AI Providers"
    );

    isOffline = false;
    await act(async () => router.navigate("/settings/general"));
    expect(container.textContent).not.toContain("couldn’t load");
    expect(container.textContent).toContain("5");
    expect(container.querySelector("a")?.textContent).toContain(
      "Add: AI Providers"
    );
  });
});
