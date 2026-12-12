import { Suspense } from "react";
import { useLocation, useNavigate, useParams } from "react-router";
import invariant from "tiny-invariant";

import { Dialog, Drawer, Flex } from "@phoenix/components";
import {
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
} from "@phoenix/components/core/dialog";
import { DRAWER_DEFAULT_MIN_SIZE } from "@phoenix/components/core/overlay/constants";
import { useDefaultDrawerSize } from "@phoenix/components/core/overlay/useDefaultDrawerSize";
import { ErrorBoundary } from "@phoenix/components/exception";
import { ShareLinkButton } from "@phoenix/components/ShareLinkButton";
import { useProjectEvaluatorDetailsOutletContext } from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsOutletContext";
import {
  SessionDetails,
  SessionDetailsSkeleton,
} from "@phoenix/pages/trace/SessionDetails";
import {
  TraceDetails,
  TraceDetailsSkeleton,
} from "@phoenix/pages/trace/TraceDetails";
import { clearSelectionScopedParams } from "@phoenix/utils/urlUtils";

/**
 * The trace or session an evaluation judged, opened over the Evaluations tab.
 * The target id is a trace id for span and trace evaluators, with the
 * evaluated span selected by search param, or a session's node id.
 */
export function ProjectEvaluatorEvaluationTargetPage() {
  const { targetId, projectId } = useParams();
  const navigate = useNavigate();
  const { search } = useLocation();
  const { projectEvaluator } = useProjectEvaluatorDetailsOutletContext();
  const isSession = projectEvaluator.evaluationTarget === "SESSION";
  const { defaultSize, onSizeChange } = useDefaultDrawerSize({
    id: "evaluator-evaluation-target-details",
  });

  invariant(targetId, "targetId is required");
  invariant(projectId, "projectId is required");

  return (
    <Drawer
      isOpen
      onClose={() =>
        navigate(
          { pathname: "..", search: clearSelectionScopedParams(search) },
          { relative: "route", replace: true }
        )
      }
      defaultSize={defaultSize}
      minSize={DRAWER_DEFAULT_MIN_SIZE}
      onResize={onSizeChange}
    >
      <Dialog>
        {({ close }) => (
          <DialogContent>
            <DialogHeader>
              <Flex direction="row" gap="size-200" alignItems="center">
                <DialogCloseButton close={close} />
                <DialogTitle>
                  {isSession ? "Session Details" : "Trace Details"}
                </DialogTitle>
              </Flex>
              <DialogTitleExtra>
                <ShareLinkButton
                  preserveSearchParams
                  buttonText="Share"
                  tooltipText="Copy details link to clipboard"
                  successText="Details link copied to clipboard"
                />
              </DialogTitleExtra>
            </DialogHeader>
            <ErrorBoundary>
              <Suspense
                key={targetId}
                fallback={
                  isSession ? (
                    <SessionDetailsSkeleton />
                  ) : (
                    <TraceDetailsSkeleton />
                  )
                }
              >
                {isSession ? (
                  <SessionDetails sessionId={targetId} />
                ) : (
                  <TraceDetails traceId={targetId} projectId={projectId} />
                )}
              </Suspense>
            </ErrorBoundary>
          </DialogContent>
        )}
      </Dialog>
    </Drawer>
  );
}
