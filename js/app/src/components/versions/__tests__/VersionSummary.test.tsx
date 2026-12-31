import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { PreferencesProvider } from "@phoenix/contexts";

import { VersionSummary } from "../VersionSummary";

describe("VersionSummary", () => {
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

  it("leads with the version number", async () => {
    await act(async () => {
      root.render(
        <PreferencesProvider>
          <VersionSummary
            id="RGVjaXNpb25WZXJzaW9uOjI="
            sequenceNumber={2}
            createdAt="2026-12-09T17:09:00Z"
          />
        </PreferencesProvider>
      );
    });
    expect(container.textContent).toMatch(/^v2RGVjaXNpb25WZXJzaW9uOjI=/);
  });
});
