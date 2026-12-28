import { CalendarDate } from "@internationalized/date";
import { act, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";
import { GlobalStyles } from "@phoenix/GlobalStyles";

import { MatchText } from "../commandpalette/MatchText";
import { RangeCalendar } from "../datetime/RangeCalendar";
import { KeyboardToken } from "../KeyboardToken";

const VAR_REFERENCE = /var\(\s*(--[\w-]+)/g;

function* styleRules(rules: CSSRuleList): Generator<CSSStyleRule> {
  for (const rule of Array.from(rules)) {
    if (rule instanceof CSSStyleRule) {
      yield rule;
    } else if ("cssRules" in rule) {
      yield* styleRules((rule as CSSGroupingRule).cssRules);
    }
  }
}

/**
 * Lists every custom property that a style rule matching `element` reads with
 * `var()` but that has no value on the element, as `property: --name`.
 */
function undefinedCustomProperties(element: Element): string[] {
  const computed = getComputedStyle(element);
  const missing = new Set<string>();
  let references = 0;
  for (const sheet of Array.from(document.styleSheets)) {
    for (const rule of styleRules(sheet.cssRules)) {
      if (!element.matches(rule.selectorText)) {
        continue;
      }
      for (const property of Array.from(rule.style)) {
        const value = rule.style.getPropertyValue(property);
        for (const [, name] of value.matchAll(VAR_REFERENCE)) {
          references += 1;
          if (computed.getPropertyValue(name).trim() === "") {
            missing.add(`${property}: ${name}`);
          }
        }
      }
    }
  }
  // Guard against a vacuous pass: the components under test all style
  // themselves with tokens, so finding none means the rules were not read
  expect(references).toBeGreaterThan(0);
  return [...missing];
}

describe("theme tokens used by core components", () => {
  installTestMatchMedia();

  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
  });

  function render(theme: "light" | "dark", element: ReactNode) {
    act(() => {
      root.render(
        <ThemeProvider themeMode={theme}>
          <GlobalStyles />
          {element}
        </ThemeProvider>
      );
    });
  }

  function query(selector: string): Element {
    const element = container.querySelector(selector);
    if (element === null) {
      throw new Error(`no element matched ${selector}`);
    }
    return element;
  }

  it("reports a var() the theme does not define", () => {
    render("light", <span className="undefined-token-probe">probe</span>);
    const style = document.createElement("style");
    style.textContent = `.undefined-token-probe { color: var(--global-text-color-900); background-color: var(--not-a-theme-token); }`;
    document.head.appendChild(style);
    try {
      expect(
        undefinedCustomProperties(query(".undefined-token-probe"))
      ).toEqual(["background-color: --not-a-theme-token"]);
    } finally {
      style.remove();
    }
  });

  describe.each(["light", "dark"] as const)("in the %s theme", (theme) => {
    it("defines every token the quiet KeyboardToken reads", () => {
      render(theme, <KeyboardToken variant="quiet">K</KeyboardToken>);
      expect(undefinedCustomProperties(query("kbd"))).toEqual([]);
    });

    it("defines every token the MatchText highlight reads", () => {
      render(theme, <MatchText text="light-theme" match="light" />);
      expect(undefinedCustomProperties(query("mark.match-text"))).toEqual([]);
    });

    it("defines every token an invalid RangeCalendar cell reads", () => {
      render(
        theme,
        <RangeCalendar
          aria-label="Range"
          isInvalid
          defaultValue={{
            start: new CalendarDate(2026, 6, 10),
            end: new CalendarDate(2026, 6, 12),
          }}
        />
      );
      expect(
        undefinedCustomProperties(
          query(".react-aria-CalendarCell[data-invalid]")
        )
      ).toEqual([]);
    });
  });
});
