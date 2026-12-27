import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeContext } from "@phoenix/contexts/ThemeContext";

import { LatestVersionCell } from "../LatestVersionCell";

describe("LatestVersionCell", () => {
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

  it("links the version number to the version", async () => {
    await act(async () => {
      root.render(
        <MemoryRouter>
          <ThemeContext.Provider
            value={{
              theme: "dark",
              themeMode: "dark",
              systemTheme: "dark",
              setThemeMode: vi.fn(),
            }}
          >
            <LatestVersionCell
              versionId="UHJvbXB0VmVyc2lvbjoy"
              sequenceNumber={3}
              to="/prompts/UHJvbXB0OjE=/versions/UHJvbXB0VmVyc2lvbjoy"
            />
          </ThemeContext.Provider>
        </MemoryRouter>
      );
    });
    const link = container.querySelector("a");
    expect(link?.textContent).toBe("v3");
    expect(link?.getAttribute("href")).toBe(
      "/prompts/UHJvbXB0OjE=/versions/UHJvbXB0VmVyc2lvbjoy"
    );
  });
});
