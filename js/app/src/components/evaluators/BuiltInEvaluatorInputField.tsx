import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { EvaluatorPathField } from "@phoenix/components/evaluators/EvaluatorPathField";
import { getEvaluatorInputPlaceholder } from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import type { MappingMode } from "@phoenix/components/evaluators/SwitchableEvaluatorInput";
import { SwitchableEvaluatorInput } from "@phoenix/components/evaluators/SwitchableEvaluatorInput";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";

/**
 * An input of a built-in evaluator, set to a path on the example or to fixed
 * text.
 */
export function BuiltInEvaluatorInputField({
  variableName,
  label,
  literalPlaceholder,
  defaultMode,
  isRequired = false,
}: {
  /** The evaluator argument this field sets. */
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
