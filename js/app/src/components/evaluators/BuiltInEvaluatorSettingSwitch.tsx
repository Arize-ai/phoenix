import { useId } from "react";
import { Controller } from "react-hook-form";

import { Flex, Label, Switch, Text } from "@phoenix/components";
import { useBuiltInEvaluatorForm } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { parseBooleanArgument } from "@phoenix/components/evaluators/utils";

/**
 * A boolean setting of a built-in evaluator, stored as a literal argument.
 * The description sits under the switch, like a field's help text, because
 * a switch keeps its own content on one line.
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
  const descriptionId = useId();
  return (
    <Controller
      name={`literalMapping.${argumentName}`}
      control={control}
      defaultValue={defaultValue}
      render={({ field }) => (
        <Flex direction="column" gap="size-50">
          <Switch
            {...field}
            aria-describedby={descriptionId}
            value={String(field.value ?? "")}
            onChange={(value) => field.onChange(value)}
            isSelected={parseBooleanArgument({
              value: field.value,
              defaultValue,
            })}
          >
            <Label>{label}</Label>
          </Switch>
          <Text id={descriptionId} size="XS" color="text-500">
            {description}
          </Text>
        </Flex>
      )}
    />
  );
}
