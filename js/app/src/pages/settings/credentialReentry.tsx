import isEqual from "lodash/isEqual";
import { createContext, useContext } from "react";

import type { RedactedCredentialFieldProps } from "@phoenix/components";
import { RedactedCredentialField } from "@phoenix/components";
import type { GenerativeModelSDK } from "@phoenix/constants/generativeConstants";
import { isBlankHeaderRow } from "@phoenix/schemas/httpHeadersSchema";
import { assertUnreachable } from "@phoenix/typeUtils";
import { isRedacted } from "@phoenix/utils/redactionUtils";

import type {
  ProviderFormData,
  ProviderHeaderFormRow,
} from "./CustomProviderForm";

export const CREDENTIAL_REENTRY_MESSAGE =
  "Enter this again. A saved value only works with the connection settings it was saved with.";

const SECRET_FIELDS_BY_SDK: Readonly<
  Record<GenerativeModelSDK, readonly string[]>
> = {
  OPENAI: ["openai_api_key"],
  AZURE_OPENAI: ["azure_api_key", "azure_client_secret"],
  ANTHROPIC: ["anthropic_api_key"],
  AWS_BEDROCK: ["aws_secret_access_key", "aws_session_token"],
  GOOGLE_GENAI: ["google_api_key"],
  TYPESAFE: ["typesafe_api_key"],
};

function getHeaderRows(
  values: ProviderFormData
): readonly ProviderHeaderFormRow[] {
  switch (values.sdk) {
    case "OPENAI":
      return values.openai_default_headers ?? [];
    case "AZURE_OPENAI":
      return values.azure_default_headers ?? [];
    case "ANTHROPIC":
      return values.anthropic_default_headers ?? [];
    case "AWS_BEDROCK":
      return [];
    case "GOOGLE_GENAI":
      return values.google_headers ?? [];
    case "TYPESAFE":
      return values.typesafe_default_headers ?? [];
    default:
      return assertUnreachable(values);
  }
}

function getHeadersFieldName(values: ProviderFormData): string | null {
  switch (values.sdk) {
    case "OPENAI":
      return "openai_default_headers";
    case "AZURE_OPENAI":
      return "azure_default_headers";
    case "ANTHROPIC":
      return "anthropic_default_headers";
    case "AWS_BEDROCK":
      return null;
    case "GOOGLE_GENAI":
      return "google_headers";
    case "TYPESAFE":
      return "typesafe_default_headers";
    default:
      return assertUnreachable(values);
  }
}

/**
 * The settings, other than headers, that the server binds a saved credential
 * to: where requests go and whom they authenticate as. Blank and missing
 * values are the same setting.
 */
function getDestinationAndIdentity(
  values: ProviderFormData
): Record<string, string | null> {
  const normalize = (value: string | undefined) => value?.trim() || null;
  switch (values.sdk) {
    case "OPENAI":
      return { baseUrl: normalize(values.openai_base_url) };
    case "AZURE_OPENAI":
      return {
        endpoint: normalize(values.azure_endpoint),
        ...(values.azure_auth_method === "ad_token_provider" && {
          tenantId: normalize(values.azure_tenant_id),
          clientId: normalize(values.azure_client_id),
          scope: normalize(values.azure_scope),
        }),
      };
    case "ANTHROPIC":
      return { baseUrl: normalize(values.anthropic_base_url) };
    case "AWS_BEDROCK":
      return {
        region: normalize(values.aws_region),
        endpointUrl: normalize(values.aws_endpoint_url),
        ...(values.aws_auth_method === "access_keys" && {
          accessKeyId: normalize(values.aws_access_key_id),
        }),
      };
    case "GOOGLE_GENAI":
      return { baseUrl: normalize(values.google_base_url) };
    case "TYPESAFE":
      return { baseUrl: normalize(values.typesafe_base_url) };
    default:
      return assertUnreachable(values);
  }
}

function listHeaderNames(rows: readonly ProviderHeaderFormRow[]): string[] {
  return rows
    .filter((row) => !isBlankHeaderRow(row))
    .map(({ name }) => name.trim().toLowerCase())
    .sort();
}

function listHeaderEntries(
  rows: readonly ProviderHeaderFormRow[]
): [string, string][] {
  return rows
    .filter((row) => !isBlankHeaderRow(row))
    .map(({ name, value }): [string, string] => [
      name.trim().toLowerCase(),
      value,
    ])
    .sort(([left], [right]) => left.localeCompare(right));
}

/**
 * Lists the form fields still holding a saved credential's token that the
 * server will no longer open, because a setting the token is bound to has
 * changed since the form loaded. A header's value is bound to the
 * destination, the identity and the header names; every other credential is
 * also bound to the header values.
 */
export function listCredentialsNeedingReentry({
  initialValues,
  currentValues,
}: {
  initialValues: ProviderFormData;
  currentValues: ProviderFormData;
}): string[] {
  if (currentValues.sdk !== initialValues.sdk) {
    return [];
  }
  const hasDestinationOrIdentityChanged = !isEqual(
    getDestinationAndIdentity(initialValues),
    getDestinationAndIdentity(currentValues)
  );
  const initialHeaders = getHeaderRows(initialValues);
  const currentHeaders = getHeaderRows(currentValues);
  const haveHeaderNamesChanged = !isEqual(
    listHeaderNames(initialHeaders),
    listHeaderNames(currentHeaders)
  );
  const haveHeadersChanged = !isEqual(
    listHeaderEntries(initialHeaders),
    listHeaderEntries(currentHeaders)
  );
  const fieldValues = currentValues as unknown as Record<string, unknown>;
  const fieldNames: string[] = [];
  if (hasDestinationOrIdentityChanged || haveHeadersChanged) {
    for (const fieldName of SECRET_FIELDS_BY_SDK[currentValues.sdk]) {
      const fieldValue = fieldValues[fieldName];
      if (typeof fieldValue === "string" && isRedacted(fieldValue)) {
        fieldNames.push(fieldName);
      }
    }
  }
  const headersFieldName = getHeadersFieldName(currentValues);
  if (
    headersFieldName &&
    (hasDestinationOrIdentityChanged || haveHeaderNamesChanged)
  ) {
    currentHeaders.forEach(({ value }, index) => {
      if (isRedacted(value)) {
        fieldNames.push(`${headersFieldName}.${index}.value`);
      }
    });
  }
  return fieldNames;
}

const CredentialReentryContext = createContext<ReadonlySet<string>>(new Set());

export const CredentialReentryProvider = CredentialReentryContext.Provider;

/**
 * A credential field in the provider form. It asks for the value again when
 * its saved token no longer matches the connection settings.
 */
export function ProviderCredentialField(props: RedactedCredentialFieldProps) {
  const fieldsNeedingReentry = useContext(CredentialReentryContext);
  const needsReentry =
    props.name != null && fieldsNeedingReentry.has(props.name);
  return (
    <RedactedCredentialField
      {...props}
      errorMessage={
        props.errorMessage ??
        (needsReentry ? CREDENTIAL_REENTRY_MESSAGE : undefined)
      }
    />
  );
}
