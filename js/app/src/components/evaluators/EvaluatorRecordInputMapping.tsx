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
import type { EvaluatorRecordKind } from "@phoenix/types";

/**
 * A mapping row for each declared variable: a path on the record, or fixed
 * text on a dataset evaluator. A variable named after a record field (`input`,
 * `output`, `metadata`, or a dataset example's `reference`) reads that field
 * when left blank.
 */
export const EvaluatorRecordInputMapping = ({
  recordKind,
  requiredVariables,
  emptyState,
  canDescribeInputs = true,
}: {
  recordKind: EvaluatorRecordKind;
  /** Shown instead of the rows when the evaluator declares no variables. */
  emptyState?: ReactNode;
  /** Defaults to every declared variable. */
  requiredVariables?: readonly string[];
  /**
   * Whether variable descriptions can be edited. Off for a form that attaches
   * an existing evaluator, since it doesn't save the evaluator's definition.
   */
  canDescribeInputs?: boolean;
}) => {
  const variables = useEvaluatorInputVariables();
  const allowsLiteral = recordKind === "dataset";
  const { control, getValues, setValue } = useEvaluatorInputMappingControlsForm(
    {
      pruneEmptyEntries: true,
      filterInitialMapping: allowsLiteral
        ? undefined
        : dropPathsShadowedByLiterals,
      declaredVariables: variables,
      pathsReplaceLiterals: !allowsLiteral,
    }
  );
  const evaluatorMappingSource = useEvaluatorStore(
    (state) => state.evaluatorMappingSource
  );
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

const mappingRowsCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  width: 100%;
`;
