import type { AnnotationOptimizationConfig } from "@phoenix/components/annotation";

import {
  getScoreBarScale,
  getUnfavorableOptimizationValue,
} from "../experimentScoreUtils";

const ratingConfig: AnnotationOptimizationConfig = {
  annotationType: "CONTINUOUS",
  optimizationDirection: "MAXIMIZE",
  lowerBound: 1,
  upperBound: 5,
};

const hallucinationConfig: AnnotationOptimizationConfig = {
  annotationType: "CONTINUOUS",
  optimizationDirection: "MINIMIZE",
  lowerBound: 0,
  upperBound: 1,
};

describe("getScoreBarScale", () => {
  it("uses the config's bounds over the fallback", () => {
    expect(
      getScoreBarScale({ config: ratingConfig, fallbackMin: 2, fallbackMax: 4 })
    ).toEqual({ min: 1, max: 5 });
  });

  it("falls back for each bound the config does not set", () => {
    expect(
      getScoreBarScale({
        config: {
          annotationType: "CONTINUOUS",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
        },
        fallbackMin: 0.2,
        fallbackMax: 0.9,
      })
    ).toEqual({ min: 0, max: 0.9 });
  });

  it("takes a categorical config's bounds from its value scores", () => {
    expect(
      getScoreBarScale({
        config: {
          annotationType: "CATEGORICAL",
          optimizationDirection: "MAXIMIZE",
          values: [
            { label: "good", score: 2 },
            { label: "bad", score: -1 },
          ],
        },
      })
    ).toEqual({ min: -1, max: 2 });
  });

  it("uses the fallback range when a lone lower bound is not below the fallback maximum", () => {
    expect(
      getScoreBarScale({
        config: {
          annotationType: "CONTINUOUS",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 1,
        },
        fallbackMin: 0.2,
        fallbackMax: 0.9,
      })
    ).toEqual({ min: 0.2, max: 0.9 });
  });

  it("has no scale for a lone config bound without a fallback for the other end", () => {
    expect(
      getScoreBarScale({
        config: {
          annotationType: "CONTINUOUS",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 1,
        },
      })
    ).toBeNull();
    expect(
      getScoreBarScale({
        config: {
          annotationType: "CONTINUOUS",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
        },
      })
    ).toBeNull();
  });

  it("keeps a single-value fallback range when there is no config", () => {
    expect(
      getScoreBarScale({ config: undefined, fallbackMin: 3, fallbackMax: 3 })
    ).toEqual({ min: 3, max: 3 });
  });

  it("has no bounds without a config or a fallback", () => {
    expect(getScoreBarScale({ config: undefined })).toEqual({
      min: null,
      max: null,
    });
  });
});

describe("getUnfavorableOptimizationValue", () => {
  it("marks a score below the midpoint of a maximized scale", () => {
    expect(
      getUnfavorableOptimizationValue({ config: ratingConfig, score: 1.92 })
    ).toBe(-1);
  });

  it("does not mark a favorable score", () => {
    expect(
      getUnfavorableOptimizationValue({ config: ratingConfig, score: 4.33 })
    ).toBeNull();
  });

  it("does not mark a score at the midpoint", () => {
    expect(
      getUnfavorableOptimizationValue({ config: ratingConfig, score: 3 })
    ).toBeNull();
  });

  it("marks a score above the midpoint of a minimized scale", () => {
    expect(
      getUnfavorableOptimizationValue({
        config: hallucinationConfig,
        score: 0.67,
      })
    ).toBe(-1);
  });

  it("uses a freeform config's threshold over the midpoint", () => {
    expect(
      getUnfavorableOptimizationValue({
        config: {
          annotationType: "FREEFORM",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
          upperBound: 1,
          threshold: 0.8,
        },
        score: 0.7,
      })
    ).toBe(-1);
  });

  it("does not mark scores without a direction or a config", () => {
    expect(
      getUnfavorableOptimizationValue({ config: undefined, score: 0 })
    ).toBeNull();
    expect(
      getUnfavorableOptimizationValue({
        config: { ...ratingConfig, optimizationDirection: "NONE" },
        score: 1,
      })
    ).toBeNull();
  });
});
