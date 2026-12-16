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
import { ShareLinkButton } from "@phoenix/components/ShareLinkButton";
import { useProjectEvaluatorDetailsOutletContext } from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsOutletContext";
import {
  TraceDetails,
  TraceDetailsSkeleton,
} from "@phoenix/pages/trace/TraceDetails";
import { clearSelectionScopedParams } from "@phoenix/utils/urlUtils";

export const PROJECT_EVALUATOR_DETAILS_ROUTE_ID = "projectEvaluatorDetails";

/**
 * A single evaluator trace, opened over the evaluator's Traces or Evaluations
 * tab. Closing it returns to the tab it opened over.
 */
export function ProjectEvaluatorTracePage() {
  const { traceId } = useParams();
  const navigate = useNavigate();
  const { search } = useLocation();
  // Rendered through a tab's outlet, so the evaluator is loaded.
  const { projectEvaluator } = useProjectEvaluatorDetailsOutletContext();
  const projectId = projectEvaluator.traceProject.id;
  const { defaultSize, onSizeChange } = useDefaultDrawerSize({
    id: "evaluator-trace-details",
  });

  invariant(traceId, "traceId is required");
  invariant(projectId, "traceProjectId is required");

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
                <DialogTitle>Trace Details</DialogTitle>
              </Flex>
              <DialogTitleExtra>
                <ShareLinkButton
                  preserveSearchParams
                  buttonText="Share"
                  tooltipText="Copy trace link to clipboard"
                  successText="Trace link copied to clipboard"
                />
              </DialogTitleExtra>
            </DialogHeader>
            <Suspense fallback={<TraceDetailsSkeleton />}>
              <TraceDetails traceId={traceId} projectId={projectId} />
            </Suspense>
          </DialogContent>
        )}
      </Dialog>
    </Drawer>
  );
}
