import { useOptimistic, useTransition } from "react";
import { useNavigate, useSearchParams } from "react-router";

import {
  PROJECT_EVALUATOR_LABEL_PARAM,
  PROJECT_EVALUATOR_OUTPUT_PARAM,
} from "@phoenix/constants/searchParams";
import type { ProjectEvaluatorResultAnnotation } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";

export type EvaluationResultSelection = {
  /** The output whose results the charts show. */
  resultAnnotation: ProjectEvaluatorResultAnnotation;
  /** The label the evaluations are filtered to; null for all of them. */
  label: string | null;
  /** The label just picked, ahead of `label` while its evaluations load. */
  optimisticLabel: string | null;
  isPending: boolean;
  selectOutput: (annotationName: string) => void;
  selectLabel: (label: string | null) => void;
};

/**
 * The output and the label chosen on a project evaluator's Evaluations tab,
 * kept in the URL. A label belongs to the output it was picked from, so the URL
 * names both, choosing another output clears the label, and a URL that names an
 * output the evaluator no longer writes selects the first output with no label.
 */
export function useEvaluationResultSelection(
  resultAnnotations: ReadonlyArray<ProjectEvaluatorResultAnnotation>
): EvaluationResultSelection {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const outputParam = searchParams.get(PROJECT_EVALUATOR_OUTPUT_PARAM);
  const primaryAnnotation = resultAnnotations[0] ?? {
    name: "",
    config: undefined,
  };
  const resultAnnotation =
    outputParam == null
      ? primaryAnnotation
      : resultAnnotations.find(({ name }) => name === outputParam);
  const shownAnnotation = resultAnnotation ?? primaryAnnotation;
  const label =
    resultAnnotation == null
      ? null
      : searchParams.get(PROJECT_EVALUATOR_LABEL_PARAM);
  const [optimisticLabel, setOptimisticLabel] = useOptimistic(label);
  const [isPending, startTransition] = useTransition();

  const selectResults = ({
    outputName,
    label: nextLabel,
  }: {
    outputName: string;
    label: string | null;
  }) => {
    const nextSearchParams = new URLSearchParams(searchParams);
    nextSearchParams.set(PROJECT_EVALUATOR_OUTPUT_PARAM, outputName);
    if (nextLabel == null) {
      nextSearchParams.delete(PROJECT_EVALUATOR_LABEL_PARAM);
    } else {
      nextSearchParams.set(PROJECT_EVALUATOR_LABEL_PARAM, nextLabel);
    }
    startTransition(async () => {
      setOptimisticLabel(nextLabel);
      // Awaited so that the transition, and with it the optimistic label,
      // lasts until the filtered evaluations show, not just until the URL
      // changes.
      await navigate({ search: `?${nextSearchParams}` }, { replace: true });
    });
  };
  return {
    resultAnnotation: shownAnnotation,
    label,
    optimisticLabel,
    isPending,
    selectOutput: (annotationName) => {
      if (annotationName !== resultAnnotation?.name) {
        selectResults({ outputName: annotationName, label: null });
      }
    },
    selectLabel: (nextLabel) =>
      selectResults({ outputName: shownAnnotation.name, label: nextLabel }),
  };
}
