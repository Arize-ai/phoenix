import { useBuiltInEvaluatorValidator } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";

const VALIDATED_FIELD_NAMES = [
  "pathMapping.expected",
  "literalMapping.expected",
  "pathMapping.actual",
  "literalMapping.actual",
] as const;

export const LevenshteinDistanceEvaluatorArguments = () => {
  useBuiltInEvaluatorValidator({
    validatorKey: "levenshteinFields",
    fieldNames: VALIDATED_FIELD_NAMES,
  });
  return (
    <>
      <BuiltInEvaluatorInputField
        variableName="expected"
        label="Expected"
        literalPlaceholder="Enter expected value"
        isRequired
      />
      <BuiltInEvaluatorInputField
        variableName="actual"
        label="Actual"
        literalPlaceholder="Enter actual value"
        isRequired
      />
      <BuiltInEvaluatorSettingSwitch
        argumentName="case_sensitive"
        label="Case sensitive"
        description="Whether comparison is case-sensitive."
        defaultValue={true}
      />
    </>
  );
};
