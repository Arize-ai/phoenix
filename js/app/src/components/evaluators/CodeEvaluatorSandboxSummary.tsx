import { css } from "@emotion/react";

import { Flex, Text } from "@phoenix/components";
import type { SandboxConfigOption } from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";

/**
 * The "Sandbox Config" section of a code evaluator form: the selected
 * sandbox's execution settings, to review before saving.
 */
export const CodeEvaluatorSandboxSummary = ({
  selectedSandboxConfig,
}: {
  selectedSandboxConfig: SandboxConfigOption | null;
}) => (
  <Flex direction="column" gap="size-100">
    <EvaluatorSectionHeader
      title="Sandbox Config"
      description="How the selected sandbox runs this evaluator."
    />
    <SandboxConfigSummary selectedSandboxConfig={selectedSandboxConfig} />
  </Flex>
);

const SandboxConfigSummary = ({
  selectedSandboxConfig,
}: {
  selectedSandboxConfig: SandboxConfigOption | null;
}) => {
  if (selectedSandboxConfig == null) {
    return (
      <Text color="text-500" size="XS">
        Choose a sandbox to review its configured execution settings.
      </Text>
    );
  }
  return (
    <ul css={sandboxConfigListCSS}>
      <SandboxConfigRow label="Name" value={selectedSandboxConfig.name} />
      {selectedSandboxConfig.timeout != null ? (
        <SandboxConfigRow
          label="Timeout"
          value={`${selectedSandboxConfig.timeout} seconds`}
        />
      ) : null}
      <SandboxConfigRow
        label="Environment variables"
        value={getSandboxEnvVarsLabel(selectedSandboxConfig.config)}
      />
      <SandboxConfigRow
        label="Internet access"
        value={getSandboxInternetAccessConfigLabel(
          selectedSandboxConfig.config
        )}
      />
      <SandboxConfigRow
        label="Dependencies"
        value={getSandboxDependenciesConfigLabel(selectedSandboxConfig.config)}
      />
    </ul>
  );
};

const sandboxConfigListCSS = css`
  margin: 0;
  padding: 0;
  list-style: none;
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-small);
  li {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: var(--global-dimension-size-200);
    padding: var(--global-dimension-size-100) var(--global-dimension-size-200);
    &:not(:last-child) {
      border-bottom: 1px solid var(--global-border-color-default);
    }
  }
`;

const SandboxConfigRow = ({
  label,
  value,
}: {
  label: string;
  value: string;
}) => {
  return (
    <li>
      <Text size="S" color="text-700">
        {label}
      </Text>
      <Text size="S">{value}</Text>
    </li>
  );
};

type SandboxConfigForLabels = {
  readonly envVars: ReadonlyArray<{ readonly name: string }>;
  readonly internetAccess: { readonly mode: "ALLOW" | "DENY" } | null;
  readonly dependencies: { readonly packages: ReadonlyArray<string> } | null;
};

function getSandboxEnvVarsLabel(config: SandboxConfigForLabels) {
  const names = config.envVars.map((ev) => ev.name);
  return names.length > 0 ? names.join(", ") : "none";
}

function getSandboxInternetAccessConfigLabel(config: SandboxConfigForLabels) {
  if (config.internetAccess == null) return "not configured";
  return config.internetAccess.mode === "ALLOW" ? "allow" : "deny";
}

function getSandboxDependenciesConfigLabel(config: SandboxConfigForLabels) {
  if (config.dependencies == null) return "none";
  const packages = config.dependencies.packages;
  return packages.length > 0 ? packages.join(", ") : "none";
}
