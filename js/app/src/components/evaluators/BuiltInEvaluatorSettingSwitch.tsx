import { Controller } from "react-hook-form";

import { Label, Switch, Text } from "@phoenix/components";
import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";

/**
 * A boolean setting of a built-in evaluator, stored as a literal argument.
 * Saved values may be strings, so "true" and "false" read as booleans too.
 */
export function BuiltInEvaluatorSettingSwitch({
  argumentName,
  label,
  description,
  defaultValue,
}: {
  argumentName: string;
  label: string;
  description: string;
  defaultValue: boolean;
}) {
  const { control } = useBuiltInEvaluatorForm();
  return (
    <Controller
      name={`literalMapping.${argumentName}`}
      control={control}
      defaultValue={defaultValue}
      render={({ field }) => (
        <Switch
          {...field}
          value={String(field.value ?? "")}
          onChange={(value) => field.onChange(value)}
          isSelected={Boolean(
            typeof field.value === "boolean"
              ? field.value
              : typeof field.value === "string"
                ? field.value.toLowerCase() === "true"
                : defaultValue
          )}
        >
          <Label>{label}</Label>
          <Text slot="description">{description}</Text>
        </Switch>
      )}
    />
  );
}
