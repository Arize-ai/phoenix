import { useCallback, useRef } from "react";
import { Controller } from "react-hook-form";

import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorInputField } from "@phoenix/components/evaluators/BuiltInEvaluatorInputField";
import { BuiltInEvaluatorSettingSwitch } from "@phoenix/components/evaluators/BuiltInEvaluatorSettingSwitch";
import { RegexField } from "@phoenix/components/RegexField";

export const RegexEvaluatorArguments = () => {
  const { control, trigger } = useBuiltInEvaluatorForm();

  // Cache for the latest async regex validation result from RegexField.
  // Read by the validate rule so trigger() returns the correct validity.
  // Initially set to true to avoid error flickering when the user starts typing.
  const regexValidCache = useRef(true);

  // Updates the cache and re-syncs RHF error state via trigger().
  const handleRegexValidationChange = useCallback(
    (valid: boolean) => {
      regexValidCache.current = valid;
      void trigger("literalMapping.pattern");
    },
    [trigger]
  );

  return (
    <>
      <Controller
        control={control}
        name="literalMapping.pattern"
        rules={{
          required: "Regex pattern is required",
          validate: () => regexValidCache.current,
        }}
        render={({ field, fieldState: { error } }) => (
          <RegexField
            {...field}
            value={String(field.value ?? "")}
            isInvalid={!!error}
            error={error?.message}
            label="Pattern*"
            placeholder="e.g. ^[0-9]+$"
            onValidationChange={handleRegexValidationChange}
          />
        )}
      />
      <BuiltInEvaluatorInputField
        variableName="text"
        label="Text"
        literalPlaceholder="Enter text value"
        isRequired
      />
      <BuiltInEvaluatorSettingSwitch
        argumentName="full_match"
        label="Full match"
        description="If true, pattern must match entire text; if false, searches for pattern anywhere."
        defaultValue={false}
      />
    </>
  );
};
