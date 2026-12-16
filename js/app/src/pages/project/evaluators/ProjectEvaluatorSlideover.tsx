import type { ReactNode, RefObject } from "react";
import { createContext, Suspense, useRef, useState } from "react";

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
 * Set by the filter field while its text differs from the condition it has
 * committed to the scope, which a form's dirty check cannot see.
 */
export const UncommittedFilterContext =
  createContext<RefObject<boolean> | null>(null);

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
  const hasUncommittedFilterRef = useRef(false);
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
          if (dirtyCheckRef.current() || hasUncommittedFilterRef.current) {
            setIsDiscardConfirmOpen(true);
            return false;
          }
          return true;
        }}
      >
        <ViewportModal size="fullscreen">
          <Dialog aria-label={title}>
            {() => (
              <UncommittedFilterContext.Provider
                value={hasUncommittedFilterRef}
              >
                <ProjectEvaluatorPreviewProvider>
                  <Suspense fallback={<Loading />}>
                    {children(close, registerDirtyCheck)}
                  </Suspense>
                </ProjectEvaluatorPreviewProvider>
              </UncommittedFilterContext.Provider>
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
