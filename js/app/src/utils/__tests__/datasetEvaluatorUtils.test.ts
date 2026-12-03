import {
  getOptimizationBounds,
  getOptimizationValueFromConfig,
} from "@phoenix/components/annotation/optimizationUtils";

import {
  datasetEvaluatorsToAnnotationConfigs,
  datasetEvaluatorToAnnotationConfigs,
  getAnnotationConfigsWithResults,
  type DatasetEvaluatorForConfig,
} from "../datasetEvaluatorUtils";

describe("datasetEvaluatorToAnnotationConfigs", () => {
  it("discriminates freeform via __typename even when bounds are present", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "judge",
          outputConfig: {
            __typename: "FreeformAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            threshold: 0.7,
            lowerBound: 0,
            upperBound: 1,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(config.annotationType).toBe("FREEFORM");
  });

  it("maps a freeform config with threshold + MAXIMIZE to a saturated optimization value", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "score",
          outputConfig: {
            __typename: "FreeformAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            threshold: 0.7,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(getOptimizationValueFromConfig({ config, score: 0.8 })).toBe(1);
    expect(getOptimizationValueFromConfig({ config, score: 0.5 })).toBe(-1);
  });

  it("maps a freeform config with bounds and MAXIMIZE to a value graded around the midpoint", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "score",
          outputConfig: {
            __typename: "FreeformAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            lowerBound: 0,
            upperBound: 1,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(getOptimizationValueFromConfig({ config, score: 0.75 })).toBeCloseTo(
      0.5
    );
    expect(getOptimizationValueFromConfig({ config, score: 0.25 })).toBeCloseTo(
      -0.5
    );
  });

  it("returns null when freeform has no valid pivot (single-ended bounds, no threshold)", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "score",
          outputConfig: {
            __typename: "FreeformAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            lowerBound: 0,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(getOptimizationValueFromConfig({ config, score: 5 })).toBeNull();
  });

  it("returns null when freeform optimizationDirection is NONE", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "score",
          outputConfig: {
            __typename: "FreeformAnnotationConfig",
            optimizationDirection: "NONE",
            threshold: 0.5,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(getOptimizationValueFromConfig({ config, score: 0.8 })).toBeNull();
  });

  it("maps a categorical config via __typename", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "sentiment",
          outputConfig: {
            __typename: "CategoricalAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            values: [
              { label: "neg", score: 0 },
              { label: "pos", score: 1 },
            ],
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(config.annotationType).toBe("CATEGORICAL");
  });

  it("maps a continuous config via __typename", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "quality",
          outputConfig: {
            __typename: "ContinuousAnnotationConfig",
            optimizationDirection: "MAXIMIZE",
            lowerBound: 0,
            upperBound: 1,
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(config.annotationType).toBe("CONTINUOUS");
  });

  it("maps a categorical MINIMIZE config to a lower-is-better optimization", () => {
    const evaluator: DatasetEvaluatorForConfig = {
      resultAnnotations: [
        {
          name: "hallucination",
          outputConfig: {
            __typename: "CategoricalAnnotationConfig",
            optimizationDirection: "MINIMIZE",
            values: [
              { label: "hallucinated", score: 1 },
              { label: "factual", score: 0 },
            ],
          },
        },
      ],
    };

    const [config] = datasetEvaluatorToAnnotationConfigs(evaluator);
    expect(getOptimizationBounds(config)).toEqual({
      lowerBound: 0,
      upperBound: 1,
      threshold: undefined,
      optimizationDirection: "MINIMIZE",
    });
  });
});

const continuousConfig = () => ({
  __typename: "ContinuousAnnotationConfig",
  optimizationDirection: "MAXIMIZE",
  lowerBound: 0,
  upperBound: 1,
});

describe("datasetEvaluatorsToAnnotationConfigs", () => {
  it("names each config after the server's annotation name", () => {
    const configs = datasetEvaluatorsToAnnotationConfigs([
      {
        resultAnnotations: [
          { name: "triage-judge.accurate", outputConfig: continuousConfig() },
          {
            name: "triage-judge.polite",
            outputConfig: {
              ...continuousConfig(),
              optimizationDirection: "MINIMIZE",
            },
          },
        ],
      },
    ]);
    expect(configs.map((config) => config.name)).toEqual([
      "triage-judge.accurate",
      "triage-judge.polite",
    ]);
    expect(configs.map((config) => config.annotationType)).toEqual([
      "CONTINUOUS",
      "CONTINUOUS",
    ]);
    expect(configs[1].optimizationDirection).toBe("MINIMIZE");
  });
});

describe("getAnnotationConfigsWithResults", () => {
  const annotationConfigs = datasetEvaluatorsToAnnotationConfigs([
    {
      resultAnnotations: [
        {
          name: "category_matches",
          outputConfig: {
            __typename: "CategoricalAnnotationConfig",
            values: [{ label: "true", score: 1 }],
          },
        },
      ],
    },
    {
      resultAnnotations: [
        {
          name: "category_matches_decision",
          outputConfig: { __typename: "ContinuousAnnotationConfig" },
        },
      ],
    },
  ]);

  it("drops configs without results", () => {
    const configs = getAnnotationConfigsWithResults({
      annotationConfigs,
      annotationNames: ["category_matches_decision"],
    });
    expect(configs.map((config) => config.name)).toEqual([
      "category_matches_decision",
    ]);
    expect(configs[0].annotationType).toBe("CONTINUOUS");
  });

  it("keeps config order and appends unconfigured names as freeform, sorted", () => {
    const configs = getAnnotationConfigsWithResults({
      annotationConfigs,
      annotationNames: [
        "sdk_eval",
        "category_matches_decision",
        "category_matches",
        "another_sdk_eval",
        "sdk_eval",
      ],
    });
    expect(configs.map((config) => config.name)).toEqual([
      "category_matches",
      "category_matches_decision",
      "another_sdk_eval",
      "sdk_eval",
    ]);
    expect(configs[3].annotationType).toBe("FREEFORM");
  });

  it("returns nothing when no annotations have results", () => {
    expect(
      getAnnotationConfigsWithResults({
        annotationConfigs,
        annotationNames: [],
      })
    ).toEqual([]);
  });
});
