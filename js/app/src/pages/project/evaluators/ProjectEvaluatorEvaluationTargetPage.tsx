import { useProjectEvaluatorDetailsOutletContext } from "@phoenix/pages/project/evaluators/projectEvaluatorDetailsOutletContext";
import { ProjectEvaluatorTargetDrawer } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTargetDrawer";

/**
 * The trace or session an evaluation judged, opened over the Evaluations tab.
 */
export function ProjectEvaluatorEvaluationTargetPage() {
  const { projectEvaluator } = useProjectEvaluatorDetailsOutletContext();
  return (
    <ProjectEvaluatorTargetDrawer
      isSession={projectEvaluator.evaluationTarget === "SESSION"}
      drawerSizeId="evaluator-evaluation-target-details"
    />
  );
}
