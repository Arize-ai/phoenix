import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { AnnotationDetailsList } from "../AnnotationDetailsList";
import type { Annotation } from "../types";

describe("AnnotationDetailsList", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({
        matches: false,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })
    );
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.unstubAllGlobals();
  });

  const renderList = (annotation: Annotation): void => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="light" disableBodyTheme>
          <MemoryRouter>
            <AnnotationDetailsList
              annotations={[annotation]}
              annotationTargetType="span"
            />
          </MemoryRouter>
        </ThemeProvider>
      );
    });
  };

  const queryEvaluatorTraceLink = (): HTMLAnchorElement | null =>
    container.querySelector<HTMLAnchorElement>(
      'a[aria-label^="View evaluation trace"]'
    );

  it("links to the evaluator trace in a new tab", () => {
    renderList({
      id: "annotation-1",
      name: "correctness",
      label: "correct",
      evaluatorTrace: {
        traceId: "abc/123",
        project: { id: "UHJvamVjdDoy" },
      },
    });
    const link = queryEvaluatorTraceLink();
    expect(link).not.toBeNull();
    expect(link?.getAttribute("href")).toBe(
      "/projects/UHJvamVjdDoy/traces/abc%2F123"
    );
    expect(link?.getAttribute("target")).toBe("_blank");
  });

  it("shows no link when the annotation has no evaluator trace", () => {
    renderList({
      id: "annotation-1",
      name: "correctness",
      label: "correct",
      evaluatorTrace: null,
    });
    expect(queryEvaluatorTraceLink()).toBeNull();
  });
});
