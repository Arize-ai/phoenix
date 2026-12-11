import type { ReactNode } from "react";
import { Suspense, useRef, useState } from "react";

import {
  Dialog,
  Loading,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import type { ViewportModalOverlayProps } from "@phoenix/components";
import {
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
} from "@phoenix/components/core/dialog";
import {
  DiscardEvaluatorChangesDialog,
  isModalUnderlay,
} from "@phoenix/components/evaluators/DiscardEvaluatorChangesDialog";
import type { EvaluatorFormDirtyCheck } from "@phoenix/components/evaluators/useEvaluatorFormDirtyCheck";
import { ErrorBoundary } from "@phoenix/components/exception";
import { BugReportErrorBoundaryFallback } from "@phoenix/components/exception/BugReportErrorBoundaryFallback";

export type RegisterDirtyCheck = (check: EvaluatorFormDirtyCheck) => void;

/**
 * The shell every evaluator form slideover renders into: the modal, the
 * unsaved-changes guard, an error screen, and the dialog itself.
 *
 * `title` is required and names the dialog, so a slideover cannot be built
 * without an accessible name. Callers pass the same string to whatever renders
 * the visible heading, which keeps the two equal by construction -- react-aria
 * cannot derive the name from the heading here, because the heading is inside
 * the `Suspense` boundary below and it stops looking before that resolves.
 */
export function EvaluatorSlideover({
  title,
  children,
  hasUncommittedChanges,
  wrapContent = (content) => content,
  ...props
}: {
  title: string;
  /** Receives a close that skips the unsaved-changes check, for after a save. */
  children: (
    close: () => void,
    registerDirtyCheck: RegisterDirtyCheck
  ) => ReactNode;
  /** Unsaved input the form's dirty check cannot see. */
  hasUncommittedChanges?: () => boolean;
  /**
   * Wraps the content outside its loading boundary, for providers whose state
   * must survive the form suspending.
   */
  wrapContent?: (content: ReactNode) => ReactNode;
} & Omit<ViewportModalOverlayProps, "children">) {
  const dirtyCheckRef = useRef<EvaluatorFormDirtyCheck>(() => false);
  const [isDiscardConfirmOpen, setIsDiscardConfirmOpen] = useState(false);
  const registerDirtyCheck = (check: EvaluatorFormDirtyCheck) => {
    dirtyCheckRef.current = check;
  };
  const close = () => props.onOpenChange?.(false);
  return (
    <>
      <ViewportModalOverlay
        {...props}
        isDismissable
        shouldCloseOnInteractOutside={isModalUnderlay}
        shouldClose={() => {
          if (dirtyCheckRef.current() || hasUncommittedChanges?.()) {
            setIsDiscardConfirmOpen(true);
            return false;
          }
          return true;
        }}
      >
        <ViewportModal size="fullscreen">
          <Dialog aria-label={title}>
            {() =>
              wrapContent(
                <ErrorBoundary
                  fallback={(fallbackProps) => (
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>{title}</DialogTitle>
                        <DialogTitleExtra>
                          <DialogCloseButton />
                        </DialogTitleExtra>
                      </DialogHeader>
                      <BugReportErrorBoundaryFallback {...fallbackProps} />
                    </DialogContent>
                  )}
                >
                  <Suspense fallback={<Loading />}>
                    {children(close, registerDirtyCheck)}
                  </Suspense>
                </ErrorBoundary>
              )
            }
          </Dialog>
        </ViewportModal>
      </ViewportModalOverlay>
      <DiscardEvaluatorChangesDialog
        isOpen={isDiscardConfirmOpen}
        onKeepEditing={() => setIsDiscardConfirmOpen(false)}
        onDiscard={() => {
          setIsDiscardConfirmOpen(false);
          close();
        }}
      />
    </>
  );
}
