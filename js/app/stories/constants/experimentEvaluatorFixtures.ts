import {
  type DatasetEvaluatorForConfig,
  datasetEvaluatorsToAnnotationConfigs,
} from "@phoenix/utils/datasetEvaluatorUtils";

const experimentDatasetEvaluators: DatasetEvaluatorForConfig[] = [
  {
    resultAnnotations: [
      {
        name: "qa_correctness",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "has_results",
        outputConfig: {
          __typename: "FreeformAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          threshold: 0.5,
          lowerBound: null,
          upperBound: null,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "sql_syntax_valid",
        outputConfig: {
          __typename: "CategoricalAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          values: [
            { label: "valid", score: 1 },
            { label: "invalid", score: 0 },
          ],
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "toxicity",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MINIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "row_overlap",
        outputConfig: {
          __typename: "FreeformAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          threshold: 0.8,
          lowerBound: null,
          upperBound: null,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "query_complexity",
        outputConfig: {
          __typename: "CategoricalAnnotationConfig",
          optimizationDirection: "NONE",
          values: [
            { label: "simple", score: 0 },
            { label: "moderate", score: 0.5 },
            { label: "complex", score: 1 },
          ],
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "mixed_evaluation",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "answer_relevance",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "column_coverage",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MAXIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
  {
    resultAnnotations: [
      {
        name: "verbosity",
        outputConfig: {
          __typename: "ContinuousAnnotationConfig",
          optimizationDirection: "MINIMIZE",
          lowerBound: 0,
          upperBound: 1,
        },
      },
    ],
  },
];

export const experimentAnnotationConfigs = datasetEvaluatorsToAnnotationConfigs(
  experimentDatasetEvaluators
);
