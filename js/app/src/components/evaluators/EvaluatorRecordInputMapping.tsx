import { css } from "@emotion/react";
import type { ReactNode } from "react";

import { EvaluatorInputDescriptionEditor } from "@phoenix/components/evaluators/EvaluatorInputDescriptionEditor";
import { useEvaluatorInputMappingControlsForm } from "@phoenix/components/evaluators/EvaluatorInputMapping";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import { EvaluatorPathField } from "@phoenix/components/evaluators/EvaluatorPathField";
import { getEvaluatorInputPlaceholder } from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import { escapeFieldNameForReactHookForm } from "@phoenix/components/evaluators/fieldNameUtils";
import { SwitchableEvaluatorInput } from "@phoenix/components/evaluators/SwitchableEvaluatorInput";
import { dropPathsShadowedByLiterals } from "@phoenix/components/evaluators/utils";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type {
  EvaluatorInputMapping as EvaluatorInputMappingValue,
  EvaluatorRecordKind,
} from "@phoenix/types";

/**
 * Where the evaluator's declared variables are read from on the record it
 * runs on, one full-width row per variable: the name above the path field,
 * and under the field what the variable should hold, when the author has
 * described it, with an "edit description" link at the end of that line that
 * edits the text in a popover, so the rows stay as tall as their fields.
 *
 * `input`, `output`, `metadata`, and a dataset example's `reference` read
 * their matching context fields when left blank. A dataset evaluator's rows
 * also offer fixed text, the same for every example. Other variables need a path unless they are optional code
 * parameters or already have a saved text binding.
 */
export const EvaluatorRecordInputMapping = ({
  recordKind,
  requiredVariables,
  emptyState,
  canDescribeInputs = true,
  filterInitialMapping = keepInputMapping,
}: {
  recordKind: EvaluatorRecordKind;
  /**
   * Shown in place of the rows when the evaluator declares no variables.
   * The controls form hook above the early return still runs then, and it
   * is what drops a removed variable's mapping from the store, so the
   * return has to stay below it.
   */
  emptyState?: ReactNode;
  /** Every declared variable when omitted, as for a prompt. */
  requiredVariables?: readonly string[];
  /**
   * Whether the form saves the evaluator's definition, so a description
   * written here persists. A form that only binds an existing evaluator
   * shows its descriptions without the link to edit them.
   */
  canDescribeInputs?: boolean;
  /**
   * Drops paths the saved mapping holds that cannot apply to this record
   * kind, before the rows are built from it.
   */
  filterInitialMapping?: (
    inputMapping: EvaluatorInputMappingValue
  ) => EvaluatorInputMappingValue;
}) => {
  const variables = useEvaluatorInputVariables();
  const allowsLiteral = recordKind === "dataset";
  const { control, getValues, setValue } = useEvaluatorInputMappingControlsForm(
    {
      pruneEmptyEntries: true,
      // Mounted under a key of the record kind, so switching what the evaluator
      // runs on rebuilds these rows without the previous record kind's paths in
      // them.
      filterInitialMapping: (inputMapping) =>
        allowsLiteral
          ? filterInitialMapping(inputMapping)
          : dropPathsShadowedByLiterals(filterInitialMapping(inputMapping)),
      declaredVariables: variables,
      pathsReplaceLiterals: !allowsLiteral,
    }
  );
  const evaluatorMappingSource = useEvaluatorStore(
    (state) => state.evaluatorMappingSource
  );
  // Without a Text mode the form drops a variable's literal once it has a
  // path, and hides a path a literal overrides, so a literal here is what the
  // variable reads; the path field shows it as its placeholder.
  const literalMapping = useEvaluatorStore(
    (state) => state.evaluator.inputMapping.literalMapping
  );
  const inputDescriptions = useEvaluatorStore(
    (state) => state.evaluator.inputDescriptions
  );
  const setInputDescription = useEvaluatorStore(
    (state) => state.setInputDescription
  );
  const setFocusedMappingVariable = useEvaluatorStore(
    (state) => state.setFocusedMappingVariable
  );
  if (variables.length === 0) {
    return emptyState ?? null;
  }
  return (
    <div css={mappingRowsCSS}>
      {variables.map((variable) => {
        const description = inputDescriptions[variable] ?? "";
        return (
          <SwitchableEvaluatorInput
            key={variable}
            fieldName={escapeFieldNameForReactHookForm(variable)}
            label={variable}
            descriptionExtra={
              canDescribeInputs ? (
                <EvaluatorInputDescriptionEditor
                  inputName={variable}
                  description={description}
                  onSave={(text) => setInputDescription(variable, text)}
                />
              ) : undefined
            }
            description={description || undefined}
            size="M"
            control={control}
            getValues={getValues}
            setValue={setValue}
            pathOptions={[]}
            allowsLiteral={allowsLiteral}
            literalPlaceholder="Enter a value"
            renderPathInput={({
              value,
              onChange,
              isInvalid,
              errorMessage,
              ariaLabel,
            }) => (
              <EvaluatorPathField
                value={value}
                onChange={onChange}
                isInvalid={isInvalid}
                errorMessage={errorMessage}
                ariaLabel={ariaLabel}
                evaluatorMappingSource={evaluatorMappingSource}
                recordKind={recordKind}
                onFocusChange={(isFocused) =>
                  setFocusedMappingVariable(isFocused ? variable : null)
                }
                placeholder={getEvaluatorInputPlaceholder({
                  variableName: variable,
                  recordKind,
                  isRequired: requiredVariables?.includes(variable) ?? true,
                  literal:
                    !allowsLiteral && Object.hasOwn(literalMapping, variable)
                      ? literalMapping[variable]
                      : undefined,
                })}
              />
            )}
          />
        );
      })}
    </div>
  );
};

function keepInputMapping(
  inputMapping: EvaluatorInputMappingValue
): EvaluatorInputMappingValue {
  return inputMapping;
}

const mappingRowsCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  width: 100%;
`;
