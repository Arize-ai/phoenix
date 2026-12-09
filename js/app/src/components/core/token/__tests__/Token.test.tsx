import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { Token } from "@phoenix/components/core/token";
import { ThemeProvider } from "@phoenix/contexts";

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

function renderToken(token: React.ReactNode) {
  act(() => {
    root.render(<ThemeProvider themeMode="dark">{token}</ThemeProvider>);
  });
  return container.firstElementChild as HTMLElement;
}

describe("Token", () => {
  it("does not show a not-allowed cursor on a disabled token with no action", () => {
    const token = renderToken(<Token isDisabled>N/A</Token>);
    expect(getComputedStyle(token).cursor).not.toBe("not-allowed");
  });

  it("shows a not-allowed cursor on a disabled token that can be pressed", () => {
    const token = renderToken(
      <Token isDisabled onPress={() => {}}>
        Label
      </Token>
    );
    expect(getComputedStyle(token).cursor).toBe("not-allowed");
  });

  it("shows a not-allowed cursor on a disabled token that can be removed", () => {
    const token = renderToken(
      <Token isDisabled onRemove={() => {}}>
        Label
      </Token>
    );
    expect(getComputedStyle(token).cursor).toBe("not-allowed");
  });
});
