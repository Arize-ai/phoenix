import { useWatch } from "react-hook-form";

import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";
import { JSONDistanceEvaluatorCodeBlock } from "@phoenix/components/evaluators/JSONDistanceEvaluatorCodeBlock";
import { parseBooleanArgument } from "@phoenix/components/evaluators/utils";

export const JSONDistanceEvaluatorArguments = () => (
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
    <BuiltInEvaluatorSettingSwitch
      argumentName="parse_strings"
      label="Parse strings as JSON"
      description="When enabled, string inputs are parsed as JSON before comparison. When disabled, inputs are compared as-is."
      defaultValue={true}
    />
  </>
);

export const JSONDistanceEvaluatorArgumentsCodeBlock = () => {
  const { control } = useBuiltInEvaluatorForm();
  const parseStrings = parseBooleanArgument({
    value: useWatch({ control, name: "literalMapping.parse_strings" }),
    defaultValue: true,
  });
  return <JSONDistanceEvaluatorCodeBlock parseStrings={parseStrings} />;
};
