import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";

import { MetadataTableCell } from "../MetadataTableCell";

installTestMatchMedia();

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
});

function renderMetadata(metadata: unknown) {
  act(() =>
    root.render(
      <ThemeProvider>
        <PreferencesProvider>
          <MetadataTableCell
            metadata={metadata}
            onFilterConditionPressed={() => {}}
          />
        </PreferencesProvider>
      </ThemeProvider>
    )
  );
}

describe("MetadataTableCell", () => {
  it("renders a bounded preview for oversized metadata", () => {
    renderMetadata(JSON.stringify({ blob: "a".repeat(1_500_000) }));
    expect(container.textContent).not.toBe("--");
    expect(container.textContent?.length ?? 0).toBeLessThan(20_000);
  });

  it("renders normal metadata", () => {
    renderMetadata(JSON.stringify({ key: "value" }));
    expect(container.textContent).toContain("key");
  });
});
