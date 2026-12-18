import { css } from "@emotion/react";
import type { Meta, StoryObj } from "@storybook/react";
import type { ReactNode } from "react";

import type { AnnotationConfig } from "@phoenix/components/annotation";
import type { AnnotationWithTrace } from "@phoenix/components/experiment";
import { ExperimentRunCellAnnotationsList } from "@phoenix/components/experiment";

import { experimentScoreConfigs } from "../../constants/experimentScoreFixtures";
import { OptionGrid } from "../../utils/OptionGrid";

function RunCell({ children }: { children: ReactNode }) {
  return (
    <div
      css={css`
        width: 440px;
      `}
    >
      {children}
    </div>
  );
}

const trace = { traceId: "trace-1", projectId: "UHJvamVjdDox" };

function makeRunAnnotations(
  scores: readonly [number, number, number, number, number]
): AnnotationWithTrace[] {
  const names = [
    "correctness",
    "hallucination",
    "quality_0_to_100",
    "rating_1_to_5",
    "relevance",
  ];
  return names.map((name, index) => ({
    id: `${name}-${scores[index]}`,
    name,
    score: scores[index],
    label: null,
    trace,
  }));
}

const baseRunAnnotations = makeRunAnnotations([1, 0.22, 100, 5, 0.83]);
const compareRunAnnotations = makeRunAnnotations([1, 0.63, 44.5, 2, 0.23]);

const verdictConfig: AnnotationConfig = {
  name: "verdict",
  annotationType: "CATEGORICAL",
  optimizationDirection: "MAXIMIZE",
  values: [
    { label: "pass", score: 1 },
    { label: "fail", score: 0 },
  ],
};

/**
 * The evaluator results under a run's output on the compare grid and in the
 * playground. Each row keeps the name, value, change against the base run
 * and actions on one line, over a bar in the evaluator's color on its
 * config's scale. Values turn red only on the unfavorable side of the
 * config's threshold or bounds midpoint.
 */
const meta: Meta<typeof ExperimentRunCellAnnotationsList> = {
  title: "Domains/Experiments/Experiment Run Cell Annotations List",
  tags: ["updated", "complete", "unreviewed"],
  component: ExperimentRunCellAnnotationsList,
  parameters: {
    layout: "centered",
    controls: { disable: true },
  },
};

export default meta;
type Story = StoryObj<typeof ExperimentRunCellAnnotationsList>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => (
    <RunCell>
      <ExperimentRunCellAnnotationsList
        annotations={baseRunAnnotations}
        annotationConfigs={experimentScoreConfigs}
        renderFilters
      />
    </RunCell>
  ),
};

export const Columns: Story = {
  tags: ["!dev"],
  parameters: { themeLayout: "column" },
  render: () => (
    <OptionGrid
      columns={[
        { label: "Base run", isCompare: false },
        { label: "Compared to base", isCompare: true },
      ]}
      alignRows="start"
      renderCell={(_row, column) =>
        column ? (
          <RunCell>
            <ExperimentRunCellAnnotationsList
              annotations={
                column.isCompare ? compareRunAnnotations : baseRunAnnotations
              }
              annotationConfigs={experimentScoreConfigs}
              showDeltas={column.isCompare}
              baseAnnotations={
                column.isCompare ? baseRunAnnotations : undefined
              }
              renderFilters
            />
          </RunCell>
        ) : null
      }
    />
  ),
};

export const ItemKinds: Story = {
  name: "Item Kinds",
  tags: ["!dev"],
  render: () => (
    <RunCell>
      <ExperimentRunCellAnnotationsList
        annotations={[
          {
            id: "correctness",
            name: "correctness",
            score: 0.25,
            label: null,
            trace,
          },
          {
            id: "verdict",
            name: "verdict",
            score: 0,
            label: "fail",
            trace,
          },
          { id: "tone", name: "tone", score: null, label: "formal" },
        ]}
        annotationErrors={[
          {
            evaluatorName: "hallucination",
            message: "The model returned no score",
            trace,
          },
        ]}
        annotationConfigs={[...experimentScoreConfigs, verdictConfig]}
        executionState="running"
        renderFilters
      />
    </RunCell>
  ),
};

export const Repetitions: Story = {
  tags: ["!dev"],
  render: () => (
    <RunCell>
      <ExperimentRunCellAnnotationsList
        annotations={baseRunAnnotations}
        annotationConfigs={experimentScoreConfigs}
        annotationSummaries={[
          { annotationName: "correctness", meanScore: 0.67 },
          { annotationName: "hallucination", meanScore: 0.31 },
          { annotationName: "quality_0_to_100", meanScore: 82.5 },
          { annotationName: "rating_1_to_5", meanScore: 4.33 },
          { annotationName: "relevance", meanScore: 0.79 },
        ]}
        numRepetitions={3}
        renderFilters
      />
    </RunCell>
  ),
};
