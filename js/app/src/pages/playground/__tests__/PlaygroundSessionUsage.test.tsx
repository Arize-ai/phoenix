import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import {
  PlaygroundProvider,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import type { PlaygroundStore } from "@phoenix/store";

import { PlaygroundSessionUsage } from "../PlaygroundSessionUsage";

installTestMatchMedia();

describe("PlaygroundSessionUsage", () => {
  let container: HTMLDivElement;
  let root: Root;
  let playgroundStore: PlaygroundStore;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  function CaptureStore({
    onCapture,
  }: {
    onCapture: (store: PlaygroundStore) => void;
  }) {
    const store = usePlaygroundStore();
    useEffect(() => {
      onCapture(store);
    }, [store, onCapture]);
    return null;
  }

  const renderUsage = async () => {
    await act(async () =>
      root.render(
        <ThemeProvider themeMode="light">
          <PlaygroundProvider modelConfigByProvider={{}}>
            <CaptureStore onCapture={(store) => (playgroundStore = store)} />
            <PlaygroundSessionUsage />
          </PlaygroundProvider>
        </ThemeProvider>
      )
    );
  };

  it("renders nothing until a run reports usage", async () => {
    await renderUsage();

    expect(container.textContent).toBe("");
  });

  it("shows the accumulated tokens and cost of every run", async () => {
    await renderUsage();
    const instanceId = playgroundStore.getState().instances[0].id;

    await act(async () => {
      playgroundStore.getState().recordSessionRunUsages([
        {
          spanId: "span-1",
          instanceId,
          usage: { cost: 0.5, tokenCount: 10 },
        },
      ]);
      playgroundStore.getState().recordSessionRunUsages([
        {
          spanId: "span-2",
          instanceId,
          usage: { cost: null, tokenCount: 4 },
        },
      ]);
    });

    expect(container.textContent).toContain("SESSION");
    expect(container.textContent).toContain("14");
    expect(container.textContent).toContain("$0.50");
  });
});
