import {
  createEvaluatorStore,
  SESSION_EVALUATOR_MAPPING_SOURCE_DEFAULT,
  SPAN_EVALUATOR_MAPPING_SOURCE_DEFAULT,
  type EvaluatorStoreProps,
} from "../evaluatorStore";

const createFreeformStore = (
  evaluatorMappingSourceState?: Pick<
    EvaluatorStoreProps,
    "evaluatorMappingSource"
  >
) =>
  createEvaluatorStore({
    evaluator: {
      kind: "CODE",
      globalName: "my_eval",
      name: "my_eval",
      description: "",
      inputMapping: { literalMapping: {}, pathMapping: {} },
      isBuiltin: false,
      includeExplanation: false,
      inputDescriptions: {},
    },
    outputConfigs: [
      {
        name: "my_eval",
        optimizationDirection: "NONE",
        threshold: null,
        lowerBound: null,
        upperBound: null,
      },
    ],
    ...evaluatorMappingSourceState,
  });

describe("evaluatorStore record kind", () => {
  it("keeps dataset mapping sources including reference data", () => {
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "dataset",
        source: {
          input: { question: "What is Phoenix?" },
          output: { answer: "An AI observability platform" },
          reference: { answer: "An observability platform for AI" },
          metadata: { category: "product" },
        },
      },
    });

    expect(store.getState().evaluatorMappingSource).toEqual({
      recordKind: "dataset",
      source: {
        input: { question: "What is Phoenix?" },
        output: { answer: "An AI observability platform" },
        reference: { answer: "An observability platform for AI" },
        metadata: { category: "product" },
      },
    });
  });

  it("keeps span mapping sources limited to runtime context fields", () => {
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "span",
        source: {
          input: { question: "What is Phoenix?" },
          output: { answer: "An AI observability platform" },
          metadata: { latency_ms: 12.5, attributes: { llm: {} } },
        },
      },
    });

    expect(store.getState().evaluatorMappingSource.source).toEqual({
      input: { question: "What is Phoenix?" },
      output: { answer: "An AI observability platform" },
      metadata: { latency_ms: 12.5, attributes: { llm: {} } },
    });
    expect(store.getState().evaluator.inputMapping).toEqual({
      literalMapping: {},
      pathMapping: {},
    });
  });

  it("keeps a recorded session context under the record kind it was bound as", () => {
    // The store is left on span: a session context is structurally identical to
    // a span one, so only the record kind the caller binds it under says what
    // it is.
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "span",
        source: SPAN_EVALUATOR_MAPPING_SOURCE_DEFAULT,
      },
    });

    store.getState().setEvaluatorMappingSource({
      recordKind: "session",
      source: {
        input: "hi",
        output: "hello",
        metadata: { duration_ms: 42, turns: [{ input: "hi" }] },
      },
    });

    // Read as a span, `turns` is metadata no span vocabulary names, and the
    // context would be dropped for an empty one.
    expect(store.getState().evaluatorMappingSource).toEqual({
      recordKind: "session",
      source: {
        input: "hi",
        output: "hello",
        metadata: { duration_ms: 42, turns: [{ input: "hi" }] },
      },
    });
  });

  it("resets the source to the new record kind's default when the record kind changes", () => {
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "span",
        source: {
          input: "What is Phoenix?",
          output: "An AI observability platform",
          metadata: {},
        },
      },
    });

    store.getState().setEvaluatorRecordKind("session");

    expect(store.getState().evaluatorMappingSource).toEqual({
      recordKind: "session",
      source: SESSION_EVALUATOR_MAPPING_SOURCE_DEFAULT,
    });
  });

  it("drops paths into metadata only the previous record kind carries", () => {
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "span",
        source: { input: null, output: null, metadata: {} },
      },
    });
    store.getState().setPathMapping({
      kind: "metadata.span_kind",
      question: "input",
    });
    store.getState().setLiteralMapping({ rubric: "helpfulness" });

    store.getState().setEvaluatorRecordKind("session");

    expect(store.getState().evaluator.inputMapping).toEqual({
      pathMapping: { question: "input" },
      literalMapping: { rubric: "helpfulness" },
    });
  });

  it("preserves raw string and null span input/output verbatim", () => {
    const store = createFreeformStore({
      evaluatorMappingSource: {
        recordKind: "span",
        source: {
          input: "What is Phoenix?",
          output: null,
          metadata: {},
        },
      },
    });

    expect(store.getState().evaluatorMappingSource.source).toEqual({
      input: "What is Phoenix?",
      output: null,
      metadata: {},
    });
  });
});

describe("evaluatorStore bounds handlers", () => {
  it("setOutputConfigLowerBoundAtIndex updates lowerBound on the freeform config", () => {
    const store = createFreeformStore();
    store.getState().setOutputConfigLowerBoundAtIndex(0, 0);
    expect(store.getState().outputConfigs[0]).toMatchObject({ lowerBound: 0 });
  });

  it("setOutputConfigUpperBoundAtIndex updates upperBound on the freeform config", () => {
    const store = createFreeformStore();
    store.getState().setOutputConfigUpperBoundAtIndex(0, 1);
    expect(store.getState().outputConfigs[0]).toMatchObject({ upperBound: 1 });
  });

  it("setOutputConfigLowerBoundAtIndex accepts null to clear the value", () => {
    const store = createFreeformStore();
    store.getState().setOutputConfigLowerBoundAtIndex(0, 0.5);
    store.getState().setOutputConfigLowerBoundAtIndex(0, null);
    expect(store.getState().outputConfigs[0]).toMatchObject({
      lowerBound: null,
    });
  });

  it("toggling optimizationDirection between NONE and MAXIMIZE preserves the threshold value", () => {
    const store = createFreeformStore();
    store.getState().setOutputConfigThresholdAtIndex(0, 0.75);
    expect(store.getState().outputConfigs[0]).toMatchObject({
      threshold: 0.75,
      optimizationDirection: "NONE",
    });

    store.getState().setOutputConfigOptimizationDirectionAtIndex(0, "MAXIMIZE");
    expect(store.getState().outputConfigs[0]).toMatchObject({
      threshold: 0.75,
      optimizationDirection: "MAXIMIZE",
    });

    store.getState().setOutputConfigOptimizationDirectionAtIndex(0, "NONE");
    expect(store.getState().outputConfigs[0]).toMatchObject({
      threshold: 0.75,
      optimizationDirection: "NONE",
    });
  });
});

describe("evaluatorStore input descriptions", () => {
  it("sets, trims, and removes what an input should hold", () => {
    const store = createFreeformStore();
    store.getState().setInputDescription("output", "  The final answer.  ");
    expect(store.getState().evaluator.inputDescriptions).toEqual({
      output: "The final answer.",
    });
    store.getState().setInputDescription("output", "   ");
    expect(store.getState().evaluator.inputDescriptions).toEqual({});
  });
});
