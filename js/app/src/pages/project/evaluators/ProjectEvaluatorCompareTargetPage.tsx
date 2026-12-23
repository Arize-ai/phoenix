import { useRouteLoaderData } from "react-router";

import type { projectEvaluatorCompareLoader } from "@phoenix/pages/project/evaluators/projectEvaluatorCompareLoader";
import { ProjectEvaluatorTargetDrawer } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTargetDrawer";

export const PROJECT_EVALUATOR_COMPARE_ROUTE_ID = "projectEvaluatorCompare";

export function ProjectEvaluatorCompareTargetPage() {
  const loaderData = useRouteLoaderData<typeof projectEvaluatorCompareLoader>(
    PROJECT_EVALUATOR_COMPARE_ROUTE_ID
  );
  return (
    <ProjectEvaluatorTargetDrawer
      isSession={loaderData?.evaluationTarget === "SESSION"}
      drawerSizeId="evaluator-compare-details"
    />
  );
}
