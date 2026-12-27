import type { ReactNode, RefObject } from "react";
import { createContext, useRef } from "react";

import type { ViewportModalOverlayProps } from "@phoenix/components";
import {
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import { ProjectEvaluatorPreviewProvider } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTestBench";

/**
 * Set by the filter field while its text differs from the condition it has
 * committed to the scope, which a form's dirty check cannot see.
 */
export const UncommittedFilterContext =
  createContext<RefObject<boolean> | null>(null);

/** The {@link EvaluatorSlideover} every project evaluator form renders into. */
export function ProjectEvaluatorSlideover({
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
  const hasUncommittedFilterRef = useRef(false);
  return (
    <EvaluatorSlideover
      {...props}
      hasUncommittedChanges={() => hasUncommittedFilterRef.current}
      wrapContent={(content) => (
        <UncommittedFilterContext.Provider value={hasUncommittedFilterRef}>
          <ProjectEvaluatorPreviewProvider>
            {content}
          </ProjectEvaluatorPreviewProvider>
        </UncommittedFilterContext.Provider>
      )}
    >
      {children}
    </EvaluatorSlideover>
  );
}
