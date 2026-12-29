import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { ThemeProvider } from "@phoenix/contexts";

import { ExperimentScoreBar } from "../ExperimentScoreBar";

installTestMatchMedia();
installTestStorage();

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

async function renderScoreBar(score: number | null) {
  await act(async () => {
    root.render(
      <ThemeProvider themeMode="light" disableBodyTheme>
        <ExperimentScoreBar
          score={score}
          scale={{ min: 1, max: 5 }}
          color="red"
          label="rating mean score"
        />
      </ThemeProvider>
    );
  });
}

describe("ExperimentScoreBar", () => {
  it("announces the score, not its position on the scale", async () => {
    await renderScoreBar(4.67);
    const bar = container.querySelector('[role="progressbar"]');
    expect(bar?.getAttribute("aria-label")).toBe("rating mean score");
    expect(bar?.getAttribute("aria-valuetext")).toBe("4.67");
  });

  it("exposes no progress bar when there is no score", async () => {
    await renderScoreBar(null);
    expect(container.querySelector('[role="progressbar"]')).toBeNull();
    expect(container.firstElementChild?.getAttribute("aria-hidden")).toBe(
      "true"
    );
  });
});
