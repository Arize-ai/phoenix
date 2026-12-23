import type { AnnotationMetricsView } from "./annotationMetricsUtils";
import { ChartViewMenu, ChartViewMenuField } from "./ChartViewMenu";

const ANNOTATION_METRICS_VIEWS: ReadonlyArray<{
  id: AnnotationMetricsView;
  label: string;
}> = [
  { id: "scores", label: "Scores" },
  { id: "labels", label: "Labels" },
];

export function AnnotationMetricsViewMenu({
  view,
  onChange,
}: {
  view: AnnotationMetricsView;
  onChange: (view: AnnotationMetricsView) => void;
}) {
  return (
    <ChartViewMenu aria-label="Choose evaluation metric view">
      <ChartViewMenuField
        label="View"
        options={ANNOTATION_METRICS_VIEWS}
        selectedKey={view}
        onSelectionChange={onChange}
      />
    </ChartViewMenu>
  );
}
