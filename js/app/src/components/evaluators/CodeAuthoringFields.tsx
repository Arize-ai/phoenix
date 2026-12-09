import type { ReactNode } from "react";

import { Flex } from "@phoenix/components";
import { CodeEvaluatorAnnotationSection } from "@phoenix/components/evaluators/CodeEvaluatorAnnotationSection";
import {
  CodeEvaluatorLanguageField,
  CodeEvaluatorSandboxField,
  type SandboxConfigOption,
} from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import { CodeEvaluatorSandboxSummary } from "@phoenix/components/evaluators/CodeEvaluatorSandboxSummary";
import { CodeEvaluatorSourceEditor } from "@phoenix/components/evaluators/CodeEvaluatorSourceEditor";
import {
  type CodeEvaluatorResetSource,
  getDefaultCodeEvaluatorSource,
} from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { CodeEvaluatorLanguage } from "@phoenix/types";

/**
 * The "Evaluator Code" section of a code evaluator form: the section header
 * hosting the compact language and sandbox pickers, the source editor, the
 * output annotation config, and the selected sandbox's settings. Switching language swaps in that language's
 * default source, unless the user has already edited it.
 */
export const CodeAuthoringFields = ({
  language,
  onLanguageChange,
  sandboxConfigs,
  selectedSandboxConfigId,
  onSandboxChange,
  sourceCode,
  onSourceCodeChange,
  isLanguageDisabled = false,
  isSandboxRequired = true,
  onFieldChange,
  resetSource,
}: {
  language: CodeEvaluatorLanguage;
  /** Omit when the language is fixed, e.g. for an existing evaluator. */
  onLanguageChange?: (language: CodeEvaluatorLanguage) => void;
  sandboxConfigs: SandboxConfigOption[];
  selectedSandboxConfigId: string | null;
  onSandboxChange: (sandboxConfigId: string | null) => void;
  sourceCode: string;
  onSourceCodeChange: (sourceCode: string) => void;
  isLanguageDisabled?: boolean;
  isSandboxRequired?: boolean;
  onFieldChange?: () => void;
  /** What the editor's Reset restores; omitted, the language's default. */
  resetSource?: CodeEvaluatorResetSource | null;
}): ReactNode => {
  const recordKind = useEvaluatorStore(
    (state) => state.evaluatorMappingSource.recordKind
  );
  const handleLanguageChange = (nextLanguage: CodeEvaluatorLanguage) => {
    onFieldChange?.();
    // Auto-swap only if sourceCode is still the generated placeholder — never
    // overwrite user-authored code.
    if (sourceCode === getDefaultCodeEvaluatorSource(language, recordKind)) {
      onSourceCodeChange(
        getDefaultCodeEvaluatorSource(nextLanguage, recordKind)
      );
    }
    onLanguageChange?.(nextLanguage);
  };
  return (
    <Flex direction="column" gap="size-200">
      <EvaluatorSectionHeader
        title="Evaluator Code"
        description="Define the source code for your evaluator."
        extra={
          <Flex direction="row" gap="size-100" alignItems="center">
            <CodeEvaluatorLanguageField
              language={language}
              onChange={handleLanguageChange}
              isDisabled={isLanguageDisabled}
              isRequired
              hideLabel
            />
            <CodeEvaluatorSandboxField
              sandboxConfigs={sandboxConfigs}
              language={language}
              selectedSandboxConfigId={selectedSandboxConfigId}
              onSelectionChange={(sandboxConfigId) => {
                onFieldChange?.();
                onSandboxChange(sandboxConfigId);
              }}
              isRequired={isSandboxRequired}
              hideLabel
            />
          </Flex>
        }
      />
      <CodeEvaluatorSourceEditor
        language={language}
        sourceCode={sourceCode}
        resetSource={resetSource}
        onChange={(nextSourceCode) => {
          onFieldChange?.();
          onSourceCodeChange(nextSourceCode);
        }}
      />
      <CodeEvaluatorAnnotationSection onChange={onFieldChange} />
      <CodeEvaluatorSandboxSummary
        selectedSandboxConfig={
          sandboxConfigs.find(
            (sandboxConfig) => sandboxConfig.id === selectedSandboxConfigId
          ) ?? null
        }
      />
    </Flex>
  );
};
