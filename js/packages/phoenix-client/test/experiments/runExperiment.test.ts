import { createClassificationEvaluator } from "@arizeai/phoenix-evals";
import { MockLanguageModelV3 } from "ai/test";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as getDatasetModule from "../../src/datasets/getDataset";
import {
  asEvaluator,
  runExperiment,
} from "../../src/experiments/runExperiment";
import type { Example } from "../../src/types/datasets";
import type { EvaluatorParams } from "../../src/types/experiments";
import {
  createCriteriaEvaluator,
  SENTIMENT_ONLY_REPLY,
  TOXICITY_INVALID_LABEL_REASON,
} from "./criteriaEvaluatorFixture";

const mockDataset = {
  id: "dataset-1",
  name: "mock-dataset",
  description: "A mock dataset",
  versionId: "v1",
  metadata: {},
  examples: [
    {
      id: "ex-1",
      input: { name: "Alice" },
      output: { text: "Hello, Alice!" },
      metadata: {},
      updatedAt: new Date(),
    },
    {
      id: "ex-2",
      input: { name: "Bob" },
      output: { text: "Hello, Bob!" },
      metadata: {},
      updatedAt: new Date(),
    },
  ],
};

// A dataset uploaded with custom example ids: "id" carries the custom id
// while "nodeId" carries the server-generated node GlobalID.
const mockCustomIdDataset = {
  ...mockDataset,
  examples: [
    {
      id: "custom-1",
      nodeId: "RGF0YXNldEV4YW1wbGU6MQ==",
      input: { name: "Alice" },
      output: { text: "Hello, Alice!" },
      metadata: {},
      updatedAt: new Date(),
    },
    {
      id: "custom-2",
      nodeId: "RGF0YXNldEV4YW1wbGU6Mg==",
      input: { name: "Bob" },
      output: { text: "Hello, Bob!" },
      metadata: {},
      updatedAt: new Date(),
    },
  ],
};

describe("runExperiment (dryRun)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(getDatasetModule, "getDataset").mockResolvedValue(mockDataset);
  });

  it("runs the task and evaluators in dryRun mode", async () => {
    const task = async (example: Example) => `Hello, ${example.input.name}!`;
    const matchesEvaluator = asEvaluator({
      name: "matches",
      kind: "CODE",
      evaluate: async ({ output, expected }: EvaluatorParams) => {
        const expectedText = (expected as { text?: string })?.text ?? "";
        const outputStr = typeof output === "string" ? output : String(output);
        return {
          label: outputStr === expectedText ? "match" : "no match",
          score: outputStr === expectedText ? 1 : 0,
          explanation:
            outputStr === expectedText ? "matches" : "does not match",
          metadata: {},
        };
      },
    });
    const containsHelloEvaluator = asEvaluator({
      name: "contains-hello",
      kind: "CODE",
      evaluate: async ({ output }: EvaluatorParams) => {
        const outputStr = typeof output === "string" ? output : String(output);
        return {
          label: outputStr.includes("Hello")
            ? "contains hello"
            : "does not contain hello",
          score: outputStr.includes("Hello") ? 1 : 0,
          explanation: outputStr.includes("Hello")
            ? "contains hello"
            : "does not contain hello",
          metadata: {},
        };
      },
    });

    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [matchesEvaluator, containsHelloEvaluator],
      dryRun: true,
    });

    expect(experiment).toBeDefined();
    expect(experiment.runs).toBeDefined();
    expect(Object.keys(experiment.runs)).toHaveLength(2);
    expect(experiment.evaluationRuns).toBeDefined();
    if (experiment.evaluationRuns) {
      expect(Array.isArray(experiment.evaluationRuns)).toBe(true);
      // There should be 2 runs * 2 evaluators = 4 evaluation runs
      expect(experiment.evaluationRuns.length).toBe(4);
      // Check that the evaluation results are as expected
      for (const evalRun of experiment.evaluationRuns) {
        expect(evalRun.result).toHaveProperty("label");
        expect(evalRun.result).toHaveProperty("score");
      }
    }
  });

  it("respects dryRun count", async () => {
    const task = (example: Example) => `Hi, ${example.input.name}`;
    const evaluator = asEvaluator({
      name: "dummy",
      kind: "CODE",
      evaluate: async () => ({
        label: "ok",
        score: 1,
        explanation: "",
        metadata: {},
      }),
    });
    // Only run 1 example
    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [evaluator],
      dryRun: 1,
    });
    expect(Object.keys(experiment.runs)).toHaveLength(1);
    if (experiment.evaluationRuns) {
      expect(experiment.evaluationRuns.length).toBe(1);
    }
  });

  it("runs experiments with repetitions", async () => {
    const task = (example: Example) => `Hi, ${example.input.name}`;
    const evaluator = asEvaluator({
      name: "dummy",
      kind: "CODE",
      evaluate: async () => ({
        label: "ok",
        score: 1,
        explanation: "",
        metadata: {},
      }),
    });

    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [evaluator],
      dryRun: true,
      repetitions: 3,
    });

    // Should have 2 examples * 3 repetitions = 6 runs
    expect(Object.keys(experiment.runs)).toHaveLength(6);
    if (experiment.evaluationRuns) {
      // Should have 6 runs * 1 evaluator = 6 evaluation runs
      expect(experiment.evaluationRuns.length).toBe(6);
    }
  });

  it("defaults to 1 repetition when not specified", async () => {
    const task = (example: Example) => `Hi, ${example.input.name}`;
    const evaluator = asEvaluator({
      name: "dummy",
      kind: "CODE",
      evaluate: async () => ({
        label: "ok",
        score: 1,
        explanation: "",
        metadata: {},
      }),
    });

    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [evaluator],
      dryRun: true,
    });

    // Should have 2 examples * 1 repetition = 2 runs
    expect(Object.keys(experiment.runs)).toHaveLength(2);
    if (experiment.evaluationRuns) {
      expect(experiment.evaluationRuns.length).toBe(2);
    }
  });
  it("should throw an error if repetitions is invalid", async () => {
    await expect(
      runExperiment({
        dataset: { datasetId: mockDataset.id },
        task: () => "",
        dryRun: true,
        repetitions: 0,
      })
    ).rejects.toMatchObject({
      message: expect.stringContaining(
        "repetitions must be an integer greater than 0"
      ),
    });
    await expect(
      runExperiment({
        dataset: { datasetId: mockDataset.id },
        task: () => "",
        dryRun: true,
        repetitions: -1,
      })
    ).rejects.toMatchObject({
      message: expect.stringContaining(
        "repetitions must be an integer greater than 0"
      ),
    });
  });
  it.each([0, -1, 1.5, Number.NaN])(
    "rejects concurrency %s before fetching the dataset",
    async (concurrency) => {
      const task = vi.fn(() => "");
      await expect(
        runExperiment({
          dataset: { datasetId: mockDataset.id },
          task,
          dryRun: true,
          concurrency,
        })
      ).rejects.toThrow("concurrency must be an integer greater than 0");
      expect(getDatasetModule.getDataset).not.toHaveBeenCalled();
      expect(task).not.toHaveBeenCalled();
    }
  );
  it("records runs against the node GlobalID on custom-id datasets", async () => {
    vi.spyOn(getDatasetModule, "getDataset").mockResolvedValue(
      mockCustomIdDataset
    );
    const task = (example: Example) => `Hi, ${example.input.name}`;

    const experiment = await runExperiment({
      dataset: { datasetId: mockCustomIdDataset.id },
      task,
      dryRun: true,
    });

    // Runs identify their example by node GlobalID, not by the custom id
    const exampleIds = Object.values(experiment.runs)
      .map((run) => run.datasetExampleId)
      .sort();
    expect(exampleIds).toEqual([
      "RGF0YXNldEV4YW1wbGU6MQ==",
      "RGF0YXNldEV4YW1wbGU6Mg==",
    ]);
  });

  it("passes traceId to evaluators", async () => {
    const task = async (example: Example) => `Hello, ${example.input.name}!`;
    const evaluateFn = vi.fn(async () => ({
      label: "ok",
      score: 1,
      explanation: "",
      metadata: {},
    }));
    const evaluator = asEvaluator({
      name: "trace-check",
      kind: "CODE",
      evaluate: evaluateFn,
    });

    await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [evaluator],
      dryRun: true,
    });

    expect(evaluateFn).toHaveBeenCalledTimes(2);
    for (const call of evaluateFn.mock.calls) {
      expect(call[0]).toHaveProperty("traceId");
      expect(typeof call[0].traceId).toBe("string");
    }
  });

  it("should work with phoenix-evals evaluators", async () => {
    const task = (example: Example) => `Hi, ${example.input.name}`;
    const correctnessEvaluator = createClassificationEvaluator({
      name: "correctness",
      model: new MockLanguageModelV3({
        doGenerate: async () => ({
          finishReason: { unified: "stop", raw: undefined },
          usage: {
            inputTokens: {
              total: 10,
              noCache: 10,
              cacheRead: undefined,
              cacheWrite: undefined,
            },
            outputTokens: { total: 20, text: 20, reasoning: undefined },
          },
          content: [
            {
              type: "text",
              text: `{"label": "correct", "explanation": "because" }`,
            },
          ],
          warnings: [],
        }),
      }),
      promptTemplate: "Is the following text correct: {{output}}",
      choices: { correct: 1, incorrect: 0 },
    });
    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [correctnessEvaluator],
      dryRun: true,
    });
    expect(experiment).toBeDefined();
    expect(experiment.runs).toBeDefined();
    expect(Object.keys(experiment.runs)).toHaveLength(2);
    expect(experiment.evaluationRuns).toHaveLength(2);
    expect(experiment.evaluationRuns?.[0].annotatorKind).toBe("LLM");
    expect(experiment.evaluationRuns?.[0].name).toBe("correctness");
    expect(experiment.evaluationRuns?.[0].result).toBeDefined();
    expect(experiment.evaluationRuns?.[0].result?.label).toBe("correct");
    expect(experiment.evaluationRuns?.[0].result?.score).toBe(1);
    expect(experiment.evaluationRuns?.[0].result?.explanation).toBe("because");
  });

  it("records one evaluation per criterion for a criteria classification evaluator", async () => {
    const task = (example: Example) => `Hi, ${example.input.name}`;

    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [createCriteriaEvaluator({ reply: SENTIMENT_ONLY_REPLY })],
      dryRun: true,
    });

    expect(experiment.evaluationRuns).toHaveLength(4);
    const evaluationsByName = Object.groupBy(
      experiment.evaluationRuns ?? [],
      (evaluationRun) => evaluationRun.name
    );
    expect(evaluationsByName.sentiment).toHaveLength(2);
    for (const evaluationRun of evaluationsByName.sentiment ?? []) {
      expect(evaluationRun).toMatchObject({
        annotatorKind: "LLM",
        error: null,
        result: {
          label: "positive",
          score: 1,
          explanation: "friendly greeting",
        },
      });
    }
    expect(evaluationsByName.toxicity).toHaveLength(2);
    for (const evaluationRun of evaluationsByName.toxicity ?? []) {
      expect(evaluationRun.error).toBeNull();
      expect(evaluationRun.result).toEqual({
        explanation: TOXICITY_INVALID_LABEL_REASON,
        metadata: { failure_kind: "invalid_label" },
      });
    }
  });

  it("should work with mixed evaluators: manual asEvaluator and phoenix-evals", async () => {
    const task = (example: Example) => `Hello, ${example.input.name}!`;

    // Manual evaluator using asEvaluator
    const manualEvaluator = asEvaluator({
      name: "manual-length-check",
      kind: "CODE",
      evaluate: async ({ output }: EvaluatorParams) => {
        const outputStr = typeof output === "string" ? output : String(output);
        const isGoodLength = outputStr.length > 5 && outputStr.length < 50;
        return {
          label: isGoodLength ? "good_length" : "bad_length",
          score: isGoodLength ? 1 : 0,
          explanation: `Output length is ${outputStr.length} characters`,
          metadata: { length: outputStr.length },
        };
      },
    });

    // Phoenix-evals evaluator
    const phoenixEvaluator = createClassificationEvaluator({
      name: "politeness",
      model: new MockLanguageModelV3({
        doGenerate: async () => ({
          finishReason: { unified: "stop", raw: undefined },
          usage: {
            inputTokens: {
              total: 15,
              noCache: 15,
              cacheRead: undefined,
              cacheWrite: undefined,
            },
            outputTokens: { total: 25, text: 25, reasoning: undefined },
          },
          content: [
            {
              type: "text",
              text: `{"label": "polite", "explanation": "greeting is polite"}`,
            },
          ],
          warnings: [],
        }),
      }),
      promptTemplate: "Is this greeting polite: {{output}}",
      choices: { polite: 1, rude: 0 },
    });

    const experiment = await runExperiment({
      dataset: { datasetId: mockDataset.id },
      task,
      evaluators: [manualEvaluator, phoenixEvaluator],
      dryRun: true,
    });

    expect(experiment).toBeDefined();
    expect(experiment.runs).toBeDefined();
    expect(Object.keys(experiment.runs)).toHaveLength(2);
    expect(experiment.evaluationRuns).toBeDefined();

    if (experiment.evaluationRuns) {
      expect(Array.isArray(experiment.evaluationRuns)).toBe(true);
      // There should be 2 runs * 2 evaluators = 4 evaluation runs
      expect(experiment.evaluationRuns.length).toBe(4);

      // Check that both evaluators ran
      const manualEvalRuns = experiment.evaluationRuns.filter(
        (run) => run.name === "manual-length-check"
      );
      const phoenixEvalRuns = experiment.evaluationRuns.filter(
        (run) => run.name === "politeness"
      );

      expect(manualEvalRuns).toHaveLength(2);
      expect(phoenixEvalRuns).toHaveLength(2);

      // Check manual evaluator results
      for (const evalRun of manualEvalRuns) {
        expect(evalRun.annotatorKind).toBe("CODE");
        expect(evalRun.result).toHaveProperty("label");
        expect(evalRun.result).toHaveProperty("score");
        expect(evalRun.result).toHaveProperty("explanation");
        expect(evalRun.result).toHaveProperty("metadata");
        expect(evalRun.result?.label).toBe("good_length");
        expect(evalRun.result?.score).toBe(1);
        expect(evalRun.result?.metadata).toHaveProperty("length");
      }

      // Check phoenix-evals evaluator results
      for (const evalRun of phoenixEvalRuns) {
        expect(evalRun.annotatorKind).toBe("LLM");
        expect(evalRun.result).toHaveProperty("label");
        expect(evalRun.result).toHaveProperty("score");
        expect(evalRun.result).toHaveProperty("explanation");
        expect(evalRun.result?.label).toBe("polite");
        expect(evalRun.result?.score).toBe(1);
        expect(evalRun.result?.explanation).toBe("greeting is polite");
      }
    }
  });
});
