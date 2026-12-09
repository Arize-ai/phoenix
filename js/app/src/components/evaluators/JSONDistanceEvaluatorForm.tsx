import { useWatch } from "react-hook-form";

import {
  useBuiltInEvaluatorForm,
  useBuiltInEvaluatorValidator,
} from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";
import { JSONDistanceEvaluatorCodeBlock } from "@phoenix/components/evaluators/JSONDistanceEvaluatorCodeBlock";

const VALIDATED_FIELD_NAMES = [
  "pathMapping.expected",
  "literalMapping.expected",
  "pathMapping.actual",
  "literalMapping.actual",
] as const;

export const JSONDistanceEvaluatorInputs = () => (
  <>
    <BuiltInEvaluatorInputField
      variableName="expected"
      label="Expected"
      literalPlaceholder="Enter expected JSON"
      isRequired
    />
    <BuiltInEvaluatorInputField
      variableName="actual"
      label="Actual"
      literalPlaceholder="Enter actual JSON"
      isRequired
    />
  </>
);

export const JSONDistanceEvaluatorSettings = () => {
  useBuiltInEvaluatorValidator({
    validatorKey: "jsonDistanceFields",
    fieldNames: VALIDATED_FIELD_NAMES,
  });
  return (
    <BuiltInEvaluatorSettingSwitch
      argumentName="parse_strings"
      label="Parse strings as JSON"
      description="When enabled, string inputs are parsed as JSON before comparison. When disabled, inputs are compared as-is."
      defaultValue={true}
    />
  );
};

export const JSONDistanceEvaluatorFormCodeBlock = () => {
  const { control } = useBuiltInEvaluatorForm();
  const parseStrings =
    useWatch({ control, name: "literalMapping.parse_strings" }) ?? true;
  return (
    <JSONDistanceEvaluatorCodeBlock parseStrings={Boolean(parseStrings)} />
  );
};
