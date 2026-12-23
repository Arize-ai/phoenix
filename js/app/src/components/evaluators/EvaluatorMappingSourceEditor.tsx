import { css } from "@emotion/react";
import type { BasicSetupOptions } from "@uiw/react-codemirror";

import { Text } from "@phoenix/components";
import { JSONEditor } from "@phoenix/components/code";
import {
  Disclosure,
  DisclosureGroup,
  DisclosurePanel,
  DisclosureTrigger,
} from "@phoenix/components/core/disclosure";
import { useDebouncedJSONSync } from "@phoenix/hooks";
import type {
  EvaluatorMappingSource,
  EvaluatorRecordKind,
} from "@phoenix/types";

type EvaluatorMappingSourceFieldConfig<
  TRecordKind extends EvaluatorRecordKind,
> = {
  field: Extract<keyof EvaluatorMappingSource<TRecordKind>, string>;
  label: string;
  description: string;
};

const DATASET_FIELD_CONFIG: EvaluatorMappingSourceFieldConfig<"dataset">[] = [
  {
    field: "input",
    label: "input",
    description:
      "The example's input. When you run an experiment, your task receives inputs like this.",
  },
  {
    field: "output",
    label: "output",
    description:
      "Sample task output, shared by all examples. Replace it with data in your task's output format so the evaluator reads the right values.",
  },
  {
    field: "reference",
    label: "reference",
    description:
      "The example's output. An optional reference point for comparison.",
  },
  {
    field: "metadata",
    label: "metadata",
    description:
      "The example's metadata. Map inputs to paths in it, such as metadata.user_id.",
  },
];

const fieldListCSS = css`
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-small);
  overflow: hidden;
`;

const editorContainerCSS = css`
  min-height: 60px;
  border-radius: var(--global-rounding-small);
  background-color: var(--global-input-field-background-color);
`;

/**
 * Only a dataset example's context is authored by hand; a span or a session
 * arrives from the server and is chosen, never typed.
 */
type EvaluatorMappingSourceEditorProps = {
  recordKind: "dataset";
  value: EvaluatorMappingSource<"dataset">;
  onFieldChange: (
    field: Extract<keyof EvaluatorMappingSource<"dataset">, string>,
    value: Record<string, unknown>
  ) => void;
  editorKeyPrefix?: string;
};

export function EvaluatorMappingSourceEditor(
  props: EvaluatorMappingSourceEditorProps
) {
  return (
    <EvaluatorMappingSourceFields
      {...props}
      fieldConfig={DATASET_FIELD_CONFIG}
    />
  );
}

function EvaluatorMappingSourceFields<TRecordKind extends EvaluatorRecordKind>({
  value,
  onFieldChange,
  editorKeyPrefix = "",
  fieldConfig,
}: {
  value: EvaluatorMappingSource<TRecordKind>;
  onFieldChange: (
    field: Extract<keyof EvaluatorMappingSource<TRecordKind>, string>,
    value: Record<string, unknown>
  ) => void;
  editorKeyPrefix?: string;
  fieldConfig: EvaluatorMappingSourceFieldConfig<TRecordKind>[];
}) {
  const defaultExpandedKeys = fieldConfig.map(({ field }) => field as string);
  return (
    <div css={fieldListCSS}>
      <DisclosureGroup defaultExpandedKeys={defaultExpandedKeys}>
        {fieldConfig.map(({ field, label, description }) => (
          <EvaluatorMappingSourceFieldEditor
            key={field as string}
            field={field as string}
            label={label}
            description={description}
            value={value[field] as Record<string, unknown>}
            onChange={(newValue) => onFieldChange(field, newValue)}
            editorKey={`${editorKeyPrefix}-${field as string}`}
          />
        ))}
      </DisclosureGroup>
    </div>
  );
}

type EvaluatorMappingSourceFieldEditorProps = {
  field: string;
  label: string;
  description: string;
  value: Record<string, unknown>;
  onChange: (value: Record<string, unknown>) => void;
  editorKey: string;
};

const JSONEditorBasicSetup: BasicSetupOptions = {
  highlightActiveLine: false,
  highlightActiveLineGutter: false,
  searchKeymap: false,
};

function EvaluatorMappingSourceFieldEditor({
  field,
  label,
  description,
  value,
  onChange,
  editorKey,
}: EvaluatorMappingSourceFieldEditorProps) {
  const stringValue = JSON.stringify(value, null, 2);

  const debouncedSync = useDebouncedJSONSync<Record<string, unknown>>(onChange);

  return (
    <Disclosure id={field}>
      <DisclosureTrigger alignItems="baseline">
        <Text weight="heavy" size="XS" fontFamily="mono">
          {label}
        </Text>
        <Text
          color="text-500"
          size="XS"
          css={css`
            text-align: left;
          `}
        >
          {description}
        </Text>
      </DisclosureTrigger>
      <DisclosurePanel>
        <div css={editorContainerCSS}>
          <JSONEditor
            key={editorKey}
            value={stringValue}
            onChange={debouncedSync}
            basicSetup={JSONEditorBasicSetup}
          />
        </div>
      </DisclosurePanel>
    </Disclosure>
  );
}
