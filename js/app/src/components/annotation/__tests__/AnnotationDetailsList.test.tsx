import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { userEvent, waitFor } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { AnnotationDetailsList } from "../AnnotationDetailsList";
import { AnnotationSummaryPopover } from "../AnnotationSummaryPopover";
import type { Annotation } from "../types";

installTestMatchMedia();

const evaluatorAnnotation: Annotation = {
  id: "annotation-1",
  name: "correctness",
  label: "correct",
  evaluatorTrace: {
    traceId: "abc/123",
    project: { id: "UHJvamVjdDoy" },
  },
};

const queryEvaluatorTraceLink = (): HTMLAnchorElement | null =>
  document.body.querySelector<HTMLAnchorElement>(
    'a[aria-label^="View evaluation trace"]'
  );

describe("AnnotationDetailsList", () => {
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

  it("links to the evaluator trace in a new tab", () => {
    renderList(evaluatorAnnotation);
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

describe("AnnotationSummaryPopover", () => {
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

  it("stays open while the pointer is on the evaluator trace link", async () => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="light" disableBodyTheme>
          <MemoryRouter>
            <AnnotationSummaryPopover
              annotations={[evaluatorAnnotation]}
              annotationTargetType="span"
            >
              correctness
            </AnnotationSummaryPopover>
          </MemoryRouter>
        </ThemeProvider>
      );
    });
    const user = userEvent.setup();
    // React Aria opens previews on hover only once a pointer press has set
    // the interaction modality to pointer.
    await user.click(container);
    await user.hover(container.querySelector<HTMLElement>("button")!);
    await waitFor(() => expect(queryEvaluatorTraceLink()).not.toBeNull(), {
      timeout: 2000,
    });
    const link = queryEvaluatorTraceLink();

    await user.hover(link!);

    expect(document.body.querySelector("[role=dialog]")).not.toBeNull();
  });
});
