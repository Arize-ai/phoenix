import { getSampleSessionEvaluationContext } from "@phoenix/pages/project/evaluators/sampleSessionEvaluationContext";
import { getSampleSpanEvaluationContext } from "@phoenix/pages/project/evaluators/sampleSpanEvaluationContext";
import { getSampleTraceEvaluationContext } from "@phoenix/pages/project/evaluators/sampleTraceEvaluationContext";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types";

import { materializeEvaluatorContext } from "../evaluatorContext";
import { resolveEvaluatorPath } from "../evaluatorPathCompletions";
import type { EvaluatorSlotName } from "../evaluatorSlotDefaults";
import {
  getEvaluatorInputPlaceholder,
  getEvaluatorSlotNames,
} from "../evaluatorSlotDefaults";

/**
 * Where each record kind's sample record comes from. A record kind added to the
 * union fails to compile here until it supplies its own, rather than silently
 * being checked against another record kind's.
 */
const SAMPLE_CONTEXT_BY_RECORD_KIND: Record<
  ProjectEvaluatorRecordKind,
  () => { context: unknown }
> = {
  span: getSampleSpanEvaluationContext,
  trace: getSampleTraceEvaluationContext,
  session: getSampleSessionEvaluationContext,
};

const RECORD_KINDS = Object.keys(
  SAMPLE_CONTEXT_BY_RECORD_KIND
) as ProjectEvaluatorRecordKind[];

const sampleContextFor = (recordKind: ProjectEvaluatorRecordKind) =>
  SAMPLE_CONTEXT_BY_RECORD_KIND[recordKind]().context as Record<
    string,
    unknown
  >;

/**
 * The record path that publishes the same value a slot's identity default
 * binds. The identity default has to reach the same value, or moving to it
 * would quietly change what an unmapped slot binds. Span `input`/`output`
 * have no such path: they are the example conversion's extraction (messages
 * for an LLM span), a derivation rather than a copy of one record field.
 */
const RECORD_PATHS: Record<
  ProjectEvaluatorRecordKind,
  Partial<Record<EvaluatorSlotName, string>>
> = {
  span: {
    metadata: "metadata",
  },
  trace: {
    metadata: "metadata",
  },
  session: {
    input: "metadata.first_input",
    output: "metadata.last_output",
    metadata: "metadata",
  },
};

const boundValue = (
  recordKind: ProjectEvaluatorRecordKind,
  slotName: EvaluatorSlotName,
  path?: string
) =>
  materializeEvaluatorContext({
    recordKind,
    evaluatorMappingSource: {
      recordKind,
      source: sampleContextFor(recordKind) as never,
    },
    inputMapping: {
      pathMapping: path ? { [slotName]: path } : {},
      literalMapping: {},
    },
  })?.values[slotName];

describe("evaluator slot defaults", () => {
  // `input` and `output` are independent bindings whose values the record also
  // publishes under a name of its own. Saying so in the ghost is only safe
  // while the two agree, so the agreement is checked rather than assumed.
  it("binds what the record path it replaced bound", () => {
    for (const recordKind of RECORD_KINDS) {
      for (const slotName of getEvaluatorSlotNames(recordKind)) {
        const recordPath = RECORD_PATHS[recordKind][slotName];
        if (recordPath === undefined) {
          continue;
        }
        expect(boundValue(recordKind, slotName)).toEqual(
          boundValue(recordKind, slotName, recordPath)
        );
      }
    }
  });

  // An unmapped slot binds the context key of its own name; the ghost shows
  // that name as a path, so it has to be one the context actually holds.
  it("keeps every slot name a path the context actually holds", () => {
    for (const recordKind of RECORD_KINDS) {
      for (const path of getEvaluatorSlotNames(recordKind)) {
        expect(
          resolveEvaluatorPath({ source: sampleContextFor(recordKind), path })
        ).toMatchObject({ status: "resolved" });
      }
    }
  });
});

describe("getEvaluatorInputPlaceholder", () => {
  it("shows saved text, even on a default input, since the text is what it reads", () => {
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "output",
        recordKind: "span",
        isRequired: true,
        literal: "pinned",
      })
    ).toBe('"pinned"');
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "threshold",
        recordKind: "span",
        isRequired: false,
        literal: 0.5,
      })
    ).toBe("0.5");
  });

  it("keeps long text to one line", () => {
    const placeholder = getEvaluatorInputPlaceholder({
      variableName: "rubric",
      recordKind: "span",
      isRequired: true,
      literal: "Grade the response. ".repeat(20),
    });
    expect(placeholder.length).toBe(60);
    expect(placeholder.endsWith("…")).toBe(true);
  });

  it("names the default field, or says whether the input can be left empty", () => {
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "metadata",
        recordKind: "span",
        isRequired: true,
      })
    ).toBe("metadata");
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "context",
        recordKind: "span",
        isRequired: true,
      })
    ).toBe("Required");
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "threshold",
        recordKind: "span",
        isRequired: false,
      })
    ).toBe("Optional");
  });

  it("names a dataset example's reference, which only an example carries", () => {
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "reference",
        recordKind: "dataset",
        isRequired: true,
      })
    ).toBe("reference");
    expect(
      getEvaluatorInputPlaceholder({
        variableName: "reference",
        recordKind: "span",
        isRequired: true,
      })
    ).toBe("Required");
  });
});
