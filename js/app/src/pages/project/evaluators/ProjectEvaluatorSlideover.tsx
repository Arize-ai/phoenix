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
  DiscardEvaluatorChangesDialog,
  isModalUnderlay,
} from "@phoenix/pages/project/evaluators/DiscardEvaluatorChangesDialog";
import { ProjectEvaluatorPreviewProvider } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTestBench";
import type { EvaluatorFormDirtyCheck } from "@phoenix/pages/project/evaluators/useEvaluatorFormDirtyCheck";

/**
 * The shell every project evaluator slideover renders into: the modal, the
 * unsaved-changes guard, and the dialog itself.
 *
 * `title` is required and names the dialog, so a slideover cannot be built
 * without an accessible name. Callers pass the same string to whatever renders
 * the visible heading, which keeps the two equal by construction -- react-aria
 * cannot derive the name from the heading here, because the heading is inside
 * the `Suspense` boundary below and it stops looking before that resolves.
 */
export function ProjectEvaluatorSlideover({
  title,
  children,
  onOpenChange,
  ...props
}: {
  title: string;
  /** Receives a close that skips the unsaved-changes check, for after a save. */
  children: (
    close: () => void,
    registerDirtyCheck: RegisterDirtyCheck
  ) => ReactNode;
} & Omit<ViewportModalOverlayProps, "children">) {
  const dirtyCheckRef = useRef<EvaluatorFormDirtyCheck>(() => false);
  const [isDiscardConfirmOpen, setIsDiscardConfirmOpen] = useState(false);
  const registerDirtyCheck = (check: EvaluatorFormDirtyCheck) => {
    dirtyCheckRef.current = check;
  };
  const close = () => onOpenChange?.(false);
  return (
    <>
      <ViewportModalOverlay
        {...props}
        isDismissable
        shouldCloseOnInteractOutside={isModalUnderlay}
        onOpenChange={(isOpen) => {
          if (!isOpen && dirtyCheckRef.current()) {
            setIsDiscardConfirmOpen(true);
            return;
          }
          onOpenChange?.(isOpen);
        }}
      >
        <ViewportModal size="fullscreen">
          <Dialog aria-label={title}>
            {() => (
              <ProjectEvaluatorPreviewProvider>
                <Suspense fallback={<Loading />}>
                  {children(close, registerDirtyCheck)}
                </Suspense>
              </ProjectEvaluatorPreviewProvider>
            )}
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

export type RegisterDirtyCheck = (check: EvaluatorFormDirtyCheck) => void;
