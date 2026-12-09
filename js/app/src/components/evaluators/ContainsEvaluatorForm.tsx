import { useBuiltInEvaluatorValidator } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";

const VALIDATED_FIELD_NAMES = [
  "pathMapping.text",
  "literalMapping.text",
  "pathMapping.words",
  "literalMapping.words",
] as const;

export const ContainsEvaluatorInputs = () => (
  <>
    <BuiltInEvaluatorInputField
      variableName="text"
      label="Text"
      literalPlaceholder="Enter literal text value"
      isRequired
    />
    <BuiltInEvaluatorInputField
      variableName="words"
      label="Words"
      defaultMode="literal"
      literalPlaceholder="e.g. word1, word2, word3"
      isRequired
    />
  </>
);

export const ContainsEvaluatorSettings = () => {
  useBuiltInEvaluatorValidator({
    validatorKey: "containsFields",
    fieldNames: VALIDATED_FIELD_NAMES,
  });
  return (
    <>
      <BuiltInEvaluatorSettingSwitch
        argumentName="case_sensitive"
        label="Case sensitive"
        description="Whether to match the words case sensitive."
        defaultValue={false}
      />
      <BuiltInEvaluatorSettingSwitch
        argumentName="require_all"
        label="Require all"
        description="Whether to require all words in the list to be present in the text. If false, any word in the list can be present in the text."
        defaultValue={false}
      />
    </>
  );
};
