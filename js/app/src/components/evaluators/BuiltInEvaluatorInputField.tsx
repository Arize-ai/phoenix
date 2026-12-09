import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { EvaluatorPathField } from "@phoenix/components/evaluators/EvaluatorPathField";
import { getEvaluatorInputPlaceholder } from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import type { MappingMode } from "@phoenix/components/evaluators/SwitchableEvaluatorInput";
import { SwitchableEvaluatorInput } from "@phoenix/components/evaluators/SwitchableEvaluatorInput";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";

/**
 * One input of a built-in dataset evaluator, read from a path on the example
 * or typed in as fixed text, with the same path field as the mapping rows of
 * the other dataset evaluator forms.
 */
export function BuiltInEvaluatorInputField({
  variableName,
  label,
  literalPlaceholder,
  defaultMode,
  isRequired = false,
}: {
  /** The evaluator's argument name, which keys both mappings. */
  variableName: string;
  label: string;
  literalPlaceholder: string;
  defaultMode?: MappingMode;
  isRequired?: boolean;
}) {
  const { control, getValues, setValue } = useBuiltInEvaluatorForm();
  const evaluatorMappingSource = useEvaluatorStore(
    (state) => state.evaluatorMappingSource
  );
  const setFocusedMappingVariable = useEvaluatorStore(
    (state) => state.setFocusedMappingVariable
  );
  return (
    <SwitchableEvaluatorInput
      fieldName={variableName}
      label={label}
      defaultMode={defaultMode}
      control={control}
      getValues={getValues}
      setValue={setValue}
      pathOptions={[]}
      literalPlaceholder={literalPlaceholder}
      isRequired={isRequired}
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
          recordKind="dataset"
          onFocusChange={(isFocused) =>
            setFocusedMappingVariable(isFocused ? variableName : null)
          }
          placeholder={getEvaluatorInputPlaceholder({
            variableName,
            recordKind: "dataset",
            isRequired,
          })}
        />
      )}
    />
  );
}
