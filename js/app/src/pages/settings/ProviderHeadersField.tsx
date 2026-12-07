import { css } from "@emotion/react";
import type { Control } from "react-hook-form";
import { useController, useFieldArray } from "react-hook-form";

import {
  Button,
  FieldError,
  Icon,
  Icons,
  Input,
  Text,
  TextField,
} from "@phoenix/components";
import { isRedacted } from "@phoenix/utils/redactionUtils";

import { ProviderCredentialField } from "./credentialReentry";
import type { ProviderFormData } from "./CustomProviderForm";

/** The form fields that hold a provider's headers. */
/** The form fields holding each SDK's headers. */
export const PROVIDER_HEADERS_FIELD_NAMES = [
  "openai_default_headers",
  "azure_default_headers",
  "anthropic_default_headers",
  "google_headers",
  "typesafe_default_headers",
] as const;

type ProviderHeadersFieldName = (typeof PROVIDER_HEADERS_FIELD_NAMES)[number];

const providerHeadersCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  .provider-headers__grid {
    display: grid;
    grid-template-columns: 1fr 1fr auto;
    gap: var(--global-dimension-size-100);
  }
  .provider-headers__labels,
  .provider-headers__row {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    align-items: start;
  }
  .provider-headers__add {
    width: fit-content;
  }
`;

/**
 * Name/value rows for the HTTP headers a provider sends. Stored values are
 * masked like credentials, since headers often carry keys. Renaming a stored
 * header clears its value: the server issued that value for the old name.
 */
export function ProviderHeadersField({
  control,
  name,
  isDisabled,
}: {
  control: Control<ProviderFormData>;
  name: ProviderHeadersFieldName;
  isDisabled: boolean;
}) {
  const { fields, append, remove } = useFieldArray({ control, name });
  return (
    <div
      className="provider-headers"
      role="group"
      aria-label="Headers"
      css={providerHeadersCSS}
    >
      {fields.length > 0 ? (
        <div className="provider-headers__grid">
          <div className="provider-headers__labels" aria-hidden>
            <Text size="S" weight="heavy">
              Header
            </Text>
            <Text size="S" weight="heavy">
              Value
            </Text>
          </div>
          {fields.map((field, index) => (
            <ProviderHeaderRow
              key={field.id}
              control={control}
              name={name}
              index={index}
              isDisabled={isDisabled}
              onRemove={() => remove(index)}
            />
          ))}
        </div>
      ) : (
        <Text size="XS" color="text-700">
          No headers. Values are masked once saved, like API keys.
        </Text>
      )}
      <Button
        type="button"
        size="S"
        variant="quiet"
        className="provider-headers__add"
        leadingVisual={<Icon svg={<Icons.Plus />} />}
        isDisabled={isDisabled}
        onPress={() => append({ name: "", value: "" })}
      >
        Add header
      </Button>
    </div>
  );
}

function ProviderHeaderRow({
  control,
  name,
  index,
  isDisabled,
  onRemove,
}: {
  control: Control<ProviderFormData>;
  name: ProviderHeadersFieldName;
  index: number;
  isDisabled: boolean;
  onRemove: () => void;
}) {
  const { field: nameField, fieldState: nameState } = useController({
    control,
    name: `${name}.${index}.name`,
  });
  const { field: valueField, fieldState: valueState } = useController({
    control,
    name: `${name}.${index}.value`,
  });
  const headerName = typeof nameField.value === "string" ? nameField.value : "";
  const label = headerName.trim() || `header ${index + 1}`;
  return (
    <div className="provider-headers__row">
      <TextField
        aria-label={`Header ${index + 1} name`}
        name={nameField.name}
        value={headerName}
        onChange={(nextName) => {
          nameField.onChange(nextName);
          if (isRedacted(valueField.value)) {
            valueField.onChange("");
          }
        }}
        onBlur={nameField.onBlur}
        isDisabled={isDisabled}
        isInvalid={Boolean(nameState.error)}
        validationBehavior="aria"
      >
        <Input placeholder="X-Custom-Header" />
        {nameState.error ? (
          <FieldError>{nameState.error.message}</FieldError>
        ) : null}
      </TextField>
      <ProviderCredentialField
        aria-label={`Value of ${label}`}
        placeholder="value"
        name={valueField.name}
        value={typeof valueField.value === "string" ? valueField.value : ""}
        onChange={valueField.onChange}
        onBlur={valueField.onBlur}
        isDisabled={isDisabled}
        errorMessage={valueState.error?.message}
      />
      <Button
        type="button"
        size="M"
        variant="quiet"
        aria-label={`Remove ${label}`}
        leadingVisual={<Icon svg={<Icons.Trash />} />}
        isDisabled={isDisabled}
        onPress={onRemove}
      />
    </div>
  );
}
