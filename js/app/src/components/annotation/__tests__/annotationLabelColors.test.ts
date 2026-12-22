import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { AnnotationOptimizationConfig } from "@phoenix/components/annotation/optimizationUtils";
import {
  useCategoryChartColors,
  useSemanticChartColors,
} from "@phoenix/components/chart/colors";
import { ThemeProvider } from "@phoenix/contexts";

import {
  extendAnnotationLabelColors,
  getAnnotationLabelColor,
  getAnnotationLabelOrder,
  useConfigLabelColors,
} from "../annotationLabelColors";

installTestMatchMedia();
installTestStorage();

const COLORS = ["primary", "gray1", "gray2"];

describe("getAnnotationLabelOrder", () => {
  it("orders a categorical config's labels best score first", () => {
    expect(
      getAnnotationLabelOrder({
        annotationType: "CATEGORICAL",
        optimizationDirection: "MAXIMIZE",
        values: [
          { label: "no", score: 0 },
          { label: "yes", score: 1 },
        ],
      })
    ).toEqual(["yes", "no"]);
    expect(
      getAnnotationLabelOrder({
        annotationType: "CATEGORICAL",
        optimizationDirection: "MINIMIZE",
        values: [
          { label: "toxic", score: 1 },
          { label: "safe", score: 0 },
        ],
      })
    ).toEqual(["safe", "toxic"]);
  });

  it("keeps config order for unscored labels", () => {
    expect(
      getAnnotationLabelOrder({
        annotationType: "CATEGORICAL",
        optimizationDirection: "NONE",
        values: [
          { label: "positive", score: null },
          { label: "neutral", score: null },
          { label: "negative", score: null },
        ],
      })
    ).toEqual(["positive", "neutral", "negative"]);
  });

  it("is null without a categorical config", () => {
    expect(getAnnotationLabelOrder(undefined)).toBeNull();
    expect(
      getAnnotationLabelOrder({
        annotationType: "CONTINUOUS",
        optimizationDirection: "MAXIMIZE",
      })
    ).toBeNull();
  });
});

describe("getAnnotationLabelColor", () => {
  const config = {
    annotationType: "CATEGORICAL" as const,
    optimizationDirection: "MAXIMIZE" as const,
    values: [
      { label: "no", score: 0 },
      { label: "yes", score: 1 },
    ],
  };

  it("colors a label by its config place, whatever its list position", () => {
    expect(getAnnotationLabelColor(COLORS, 1, "yes", config)).toBe("primary");
    expect(getAnnotationLabelColor(COLORS, 0, "no", config)).toBe("gray1");
  });

  it("falls back to the list position for an unlisted label or no config", () => {
    expect(getAnnotationLabelColor(COLORS, 2, "maybe", config)).toBe("gray2");
    expect(getAnnotationLabelColor(COLORS, 4, "yes")).toBe("gray1");
  });
});

describe("extendAnnotationLabelColors", () => {
  it("cycles the colors after the first so it never repeats", () => {
    expect(extendAnnotationLabelColors(COLORS, 6)).toEqual([
      "primary",
      "gray1",
      "gray2",
      "gray1",
      "gray2",
      "gray1",
    ]);
  });

  it("returns the palette as is when it already covers the labels", () => {
    expect(extendAnnotationLabelColors(COLORS, 2)).toBe(COLORS);
  });
});

type ChartColors = {
  colors: string[];
  category: ReturnType<typeof useCategoryChartColors>;
  semantic: ReturnType<typeof useSemanticChartColors>;
};

function ColorReader({
  config,
  labels,
  onRead,
}: {
  config: AnnotationOptimizationConfig;
  labels: ReadonlyArray<string>;
  onRead: (chartColors: ChartColors) => void;
}) {
  onRead({
    colors: useConfigLabelColors(config)(labels),
    category: useCategoryChartColors(),
    semantic: useSemanticChartColors(),
  });
  return null;
}

function readColors({
  config,
  labels,
}: {
  config: AnnotationOptimizationConfig;
  labels: ReadonlyArray<string>;
}): ChartColors {
  const reads: ChartColors[] = [];
  renderToStaticMarkup(
    createElement(
      ThemeProvider,
      null,
      createElement(ColorReader, {
        config,
        labels,
        onRead: (chartColors) => reads.push(chartColors),
      })
    )
  );
  return reads[0];
}

describe("useConfigLabelColors", () => {
  it("keeps a good or bad label's color when a chart holds only that label", () => {
    const config: AnnotationOptimizationConfig = {
      annotationType: "CATEGORICAL",
      optimizationDirection: "MAXIMIZE",
      values: [
        { label: "harmful", score: 0 },
        { label: "safe", score: 1 },
      ],
    };

    const harmful = readColors({ config, labels: ["harmful"] });
    const safe = readColors({ config, labels: ["safe"] });

    expect(harmful.colors).toEqual([harmful.semantic.danger]);
    expect(safe.colors).toEqual([safe.semantic.success]);
  });

  it("colors labels in config order, then the unlisted ones", () => {
    const { colors, category } = readColors({
      config: {
        annotationType: "CATEGORICAL",
        optimizationDirection: "NONE",
        values: ["low", "medium", "high"].map((label) => ({
          label,
          score: null,
        })),
      },
      labels: ["zebra", "high", "low", "apple"],
    });

    expect(colors).toEqual([
      category.category5,
      category.category3,
      category.category1,
      category.category4,
    ]);
  });
});
