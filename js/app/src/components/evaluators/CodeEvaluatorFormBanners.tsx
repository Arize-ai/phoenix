import { Alert, LinkButton } from "@phoenix/components";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";

export const UNAVAILABLE_SAVED_SANDBOX_MESSAGE =
  "The previously selected sandbox is no longer available. Save to keep the existing sandbox, or choose a new one to update it.";

/** The banners above a code evaluator form's fields. */
export function CodeEvaluatorFormBanners({
  showValidationError,
  configError,
  hasNoSandboxConfigs,
  unavailableSandboxMessage,
  sharedMappingScope,
}: {
  /** Whether a submit found invalid fields. */
  showValidationError: boolean;
  /** Why the source, sandbox or output configs cannot be saved. */
  configError?: string;
  hasNoSandboxConfigs: boolean;
  /** Shown when the sandbox the form started with can no longer be used. */
  unavailableSandboxMessage?: string;
  /**
   * Set on an edit form, where the code is shared with every other use of the
   * evaluator but the input mapping belongs to this dataset or project.
   */
  sharedMappingScope?: "dataset" | "project";
}) {
  return (
    <>
      {sharedMappingScope ? (
        <Alert variant="warning" title="Shared evaluator">
          Code changes affect every dataset and online evaluator using this
          evaluator. Input mappings apply only to this {sharedMappingScope}.
        </Alert>
      ) : null}
      {showValidationError ? <EvaluatorValidationBanner /> : null}
      {configError ? (
        <Alert variant="danger" title="Invalid code evaluator configuration">
          {configError}
        </Alert>
      ) : null}
      {hasNoSandboxConfigs ? (
        <Alert
          variant="warning"
          banner
          extra={
            <LinkButton size="S" to="/settings/sandboxes">
              Configure a sandbox
            </LinkButton>
          }
        >
          No sandboxes configured. Configure a sandbox before creating, testing,
          or executing a code evaluator.
        </Alert>
      ) : null}
      {unavailableSandboxMessage ? (
        <Alert variant="warning" banner>
          {unavailableSandboxMessage}
        </Alert>
      ) : null}
    </>
  );
}
