import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { userEvent } from "storybook/test";

import { getBuiltInEvaluatorFormParts } from "@phoenix/components/evaluators/builtInEvaluatorFormParts";
import { BuiltInEvaluatorFormProvider } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import {
  DEFAULT_CODE_EVALUATOR_STORE_VALUES,
  type EvaluatorStoreInstance,
} from "@phoenix/store/evaluatorStore";
import type { EvaluatorInputMapping } from "@phoenix/types";

vi.mock("@phoenix/components/evaluators/EvaluatorPathField", () => ({
  EvaluatorPathField: ({
    value,
    onChange,
    ariaLabel,
    recordKind,
    placeholder,
    onFocusChange,
  }: {
    value: string;
    onChange: (value: string) => void;
    ariaLabel: string;
    recordKind: string;
    placeholder: string;
    onFocusChange?: (isFocused: boolean) => void;
  }) => (
    <input
      aria-label={ariaLabel}
      data-record-kind={recordKind}
      placeholder={placeholder}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onFocus={() => onFocusChange?.(true)}
      onBlur={() => onFocusChange?.(false)}
    />
  ),
}));
vi.mock("@phoenix/components/RegexField", () => ({
  RegexField: () => null,
}));
vi.mock("@phoenix/components/evaluators/ContainsEvaluatorCodeBlock", () => ({
  ContainsEvaluatorCodeBlock: () => null,
}));
vi.mock("@phoenix/components/evaluators/RegexEvaluatorCodeBlock", () => ({
  RegexEvaluatorCodeBlock: () => null,
}));
vi.mock("@phoenix/components/evaluators/ExactMatchEvaluatorCodeBlock", () => ({
  ExactMatchEvaluatorCodeBlock: () => null,
}));
vi.mock(
  "@phoenix/components/evaluators/LevenshteinDistanceEvaluatorCodeBlock",
  () => ({ LevenshteinDistanceEvaluatorCodeBlock: () => null })
);
vi.mock(
  "@phoenix/components/evaluators/JSONDistanceEvaluatorCodeBlock",
  () => ({
    JSONDistanceEvaluatorCodeBlock: () => null,
  })
);

type BuiltInFormCase = {
  name: string;
  pathInputs: { variableName: string; label: string }[];
};

const BUILT_IN_FORMS: BuiltInFormCase[] = [
  {
    name: "contains",
    pathInputs: [{ variableName: "text", label: "Text" }],
  },
  {
    name: "regex",
    pathInputs: [{ variableName: "text", label: "Text" }],
  },
  {
    name: "exact_match",
    pathInputs: [
      { variableName: "expected", label: "Expected" },
      { variableName: "actual", label: "Actual" },
    ],
  },
  {
    name: "levenshtein_distance",
    pathInputs: [
      { variableName: "expected", label: "Expected" },
      { variableName: "actual", label: "Actual" },
    ],
  },
  {
    name: "json_distance",
    pathInputs: [
      { variableName: "expected", label: "Expected" },
      { variableName: "actual", label: "Actual" },
    ],
  },
];

describe("built-in dataset evaluator forms", () => {
  let container: HTMLDivElement;
  let root: Root;
  let store: EvaluatorStoreInstance;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  /** The evaluator's inputs and settings, under one shared form as in the dialog. */
  const render = async ({
    name,
    inputMapping = { pathMapping: {}, literalMapping: {} },
  }: {
    name: string;
    inputMapping?: EvaluatorInputMapping;
  }) => {
    await act(async () => {
      root.render(
        <EvaluatorStoreProvider
          initialState={{
            ...DEFAULT_CODE_EVALUATOR_STORE_VALUES,
            evaluator: {
              ...DEFAULT_CODE_EVALUATOR_STORE_VALUES.evaluator,
              inputMapping,
            },
          }}
        >
          {({ store: storeInstance }) => {
            store = storeInstance;
            const { Inputs, Settings } = getBuiltInEvaluatorFormParts(name);
            return (
              <BuiltInEvaluatorFormProvider>
                <Inputs />
                <Settings />
              </BuiltInEvaluatorFormProvider>
            );
          }}
        </EvaluatorStoreProvider>
      );
    });
  };

  const getPathField = (label: string) =>
    container.querySelector<HTMLInputElement>(
      `input[aria-label="${label} path mapping"]`
    );

  describe.each(BUILT_IN_FORMS)("$name", ({ name, pathInputs }) => {
    it("maps each input with a path field over the example", async () => {
      await render({ name });
      for (const { label } of pathInputs) {
        const pathField = getPathField(label);
        expect(pathField, label).not.toBeNull();
        expect(pathField?.dataset.recordKind).toBe("dataset");
        expect(pathField?.placeholder).toBe("Required");
      }
    });

    it("tells the test bench which input has focus", async () => {
      await render({ name });
      const [{ variableName, label }] = pathInputs;
      await act(async () => getPathField(label)?.focus());
      expect(store.getState().focusedMappingVariable).toBe(variableName);
      await act(async () => getPathField(label)?.blur());
      expect(store.getState().focusedMappingVariable).toBeNull();
    });

    it("writes a path to the store before the other required inputs are filled", async () => {
      await render({ name });
      const [{ variableName, label }] = pathInputs;
      const pathField = getPathField(label);
      await act(async () => {
        await userEvent.type(pathField!, "output.answer");
      });
      expect(
        store.getState().evaluator.inputMapping.pathMapping[variableName]
      ).toBe("output.answer");
    });
  });

  it("loads a saved exact match mapping into its fields and leaves it unchanged", async () => {
    const savedMapping: EvaluatorInputMapping = {
      pathMapping: { expected: "reference.answer" },
      literalMapping: { actual: "Paris", case_sensitive: false },
    };
    await render({ name: "exact_match", inputMapping: savedMapping });
    expect(getPathField("Expected")?.value).toBe("reference.answer");
    expect(getPathField("Actual")).toBeNull();
    expect(
      container.querySelector<HTMLInputElement>(
        'input[aria-label="Actual literal value"]'
      )?.value
    ).toBe("Paris");
    expect(store.getState().evaluator.inputMapping).toEqual(savedMapping);
  });

  it("keeps a contains evaluator's words as text beside a mapped path", async () => {
    await render({
      name: "contains",
      inputMapping: {
        pathMapping: { text: "output" },
        literalMapping: { words: "Paris, Lyon" },
      },
    });
    const wordsInput = container.querySelector<HTMLInputElement>(
      'input[aria-label="Words literal value"]'
    );
    await act(async () => {
      await userEvent.clear(wordsInput!);
      await userEvent.type(wordsInput!, "Tokyo");
    });
    expect(store.getState().evaluator.inputMapping).toEqual({
      pathMapping: { text: "output" },
      literalMapping: {
        words: "Tokyo",
        case_sensitive: false,
        require_all: false,
      },
    });
  });

  it("keeps an input mapped in the dock when a setting changes afterwards", async () => {
    await render({ name: "exact_match" });
    await act(async () => {
      await userEvent.type(getPathField("Expected")!, "reference.answer");
    });
    const caseSensitiveSwitch = Array.from(
      container.querySelectorAll<HTMLLabelElement>("label")
    ).find((label) => label.textContent?.includes("Case sensitive"));
    await act(async () => {
      await userEvent.click(caseSensitiveSwitch!);
    });
    const { pathMapping, literalMapping } =
      store.getState().evaluator.inputMapping;
    expect(pathMapping.expected).toBe("reference.answer");
    expect(literalMapping.case_sensitive).toBe(false);
  });
});
