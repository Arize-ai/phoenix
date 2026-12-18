import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";

export const LevenshteinDistanceEvaluatorArguments = () => (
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
