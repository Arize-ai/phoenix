import { css } from "@emotion/react";
import type { ReactNode } from "react";

import { Alert } from "@phoenix/components/core/alert";
import { Button } from "@phoenix/components/core/button";
import { Text } from "@phoenix/components/core/content";
import {
  DialogCloseButton,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
} from "@phoenix/components/core/dialog";
import { EvaluatorForm } from "@phoenix/components/evaluators/EvaluatorForm";

export const EvaluatorFormDialogContent = ({
  title,
  submitLabel,
  cancelLabel = "Cancel",
  onCancel,
  onSubmit,
  isSubmitting,
  isSubmitDisabled = false,
  submitHint,
  error,
  errorTitle,
  banner,
  left,
  leftDock,
  right,
  renderInputVariables,
  submitButtonProps,
  contentGap = "var(--global-dimension-size-200)",
}: {
  title: string;
  submitLabel: string;
  cancelLabel?: string;
  /**
   * Replaces closing the dialog on Cancel and on the close button, e.g. to
   * confirm discarding unsaved changes first.
   */
  onCancel?: () => void;
  onSubmit: () => void;
  isSubmitting: boolean;
  isSubmitDisabled?: boolean;
  submitHint?: ReactNode;
  error?: string;
  errorTitle: string;
  banner?: ReactNode;
  left: ReactNode;
  /** Pinned under the left panel's scroll region; see {@link EvaluatorForm}. */
  leftDock?: ReactNode;
  right: ReactNode;
  renderInputVariables: (form: ReactNode) => ReactNode;
  submitButtonProps?: { [key: `data-${string}`]: string };
  contentGap?: string;
}) => {
  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogTitleExtra>
          {onCancel ? (
            <DialogCloseButton isDisabled={isSubmitting} onPress={onCancel} />
          ) : (
            <DialogCloseButton isDisabled={isSubmitting} />
          )}
        </DialogTitleExtra>
      </DialogHeader>
      <fieldset
        disabled={isSubmitting}
        css={css`
          all: unset;
          display: flex;
          flex-direction: column;
          flex: 1;
          min-height: 0;
          gap: ${contentGap};
          overflow: auto;
        `}
      >
        {banner}
        {error ? (
          <Alert variant="danger" title={errorTitle}>
            {error}
          </Alert>
        ) : null}
        {renderInputVariables(
          <EvaluatorForm left={left} leftDock={leftDock} right={right} />
        )}
      </fieldset>
      <DialogFooter>
        {submitHint ? (
          <Text size="S" color="text-500">
            {submitHint}
          </Text>
        ) : null}
        {onCancel ? (
          <Button isDisabled={isSubmitting} onPress={onCancel}>
            {cancelLabel}
          </Button>
        ) : (
          <Button slot="close" isDisabled={isSubmitting}>
            {cancelLabel}
          </Button>
        )}
        <Button
          {...submitButtonProps}
          variant="primary"
          isPending={isSubmitting}
          isDisabled={isSubmitting || isSubmitDisabled}
          onPress={onSubmit}
        >
          {submitLabel}
        </Button>
      </DialogFooter>
    </DialogContent>
  );
};
