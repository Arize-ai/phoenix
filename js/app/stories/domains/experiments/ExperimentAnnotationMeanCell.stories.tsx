import { css } from "@emotion/react";
import type { Meta, StoryObj } from "@storybook/react";
import type { ReactNode } from "react";

import { ExperimentAnnotationMeanCell } from "@phoenix/components/experiment/ExperimentAnnotationMeanCell";

import {
  experimentScoreAnnotationNames,
  experimentScoreConfigsByName,
  experimentScoreFixtures,
} from "../../constants/experimentScoreFixtures";
import { OptionGrid } from "../../utils/OptionGrid";

function ColumnCell({
  width = "150px",
  children,
}: {
  width?: string;
  children: ReactNode;
}) {
  return (
    <div
      css={css`
        width: ${width};
        text-align: right;
      `}
    >
      {children}
    </div>
  );
}

const baseline = experimentScoreFixtures[experimentScoreFixtures.length - 1];

/**
 * An experiment's mean score in an annotation column of the experiments
 * table. The bar spans the evaluator config's bounds, or the lowest to
 * highest mean across experiments when the config sets none.
 */
const meta: Meta<typeof ExperimentAnnotationMeanCell> = {
  title: "Domains/Experiments/Experiment Annotation Mean Cell",
  tags: ["updated", "complete", "unreviewed"],
  component: ExperimentAnnotationMeanCell,
  parameters: {
    layout: "centered",
    controls: { disable: true },
  },
};

export default meta;
type Story = StoryObj<typeof ExperimentAnnotationMeanCell>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => (
    <ColumnCell>
      <ExperimentAnnotationMeanCell
        annotationName="correctness"
        meanScore={0.75}
        annotatedCount={12}
        totalRunCount={12}
        config={experimentScoreConfigsByName.get("correctness")}
      />
    </ColumnCell>
  ),
};

export const Scales: Story = {
  tags: ["!dev"],
  parameters: { themeLayout: "column" },
  render: () => (
    <OptionGrid
      rows={experimentScoreFixtures.map((experiment) => ({
        label: experiment.name,
        experiment,
      }))}
      columns={experimentScoreAnnotationNames.map((annotationName) => ({
        label: annotationName,
        code: true,
        annotationName,
      }))}
      renderCell={(row, column) =>
        column ? (
          <ColumnCell>
            <ExperimentAnnotationMeanCell
              annotationName={column.annotationName}
              meanScore={row.experiment.meanScores[column.annotationName]}
              minScore={0}
              maxScore={1}
              annotatedCount={12}
              totalRunCount={12}
              config={experimentScoreConfigsByName.get(column.annotationName)}
            />
          </ColumnCell>
        ) : null
      }
    />
  ),
};

export const States: Story = {
  tags: ["!dev"],
  parameters: { themeLayout: "column" },
  render: () => (
    <OptionGrid
      rows={[
        { label: "Favorable", meanScore: 0.91, annotatedCount: 12 },
        { label: "Unfavorable", meanScore: 0.32, annotatedCount: 12 },
        { label: "Missing runs", meanScore: 0.66, annotatedCount: 8 },
        { label: "No score", meanScore: null, annotatedCount: 0 },
      ]}
      columns={[
        { label: "No baseline", delta: "none" as const },
        { label: "Baseline row", delta: "slot" as const },
        { label: "Compared to baseline", delta: "shown" as const },
      ]}
      renderCell={(row, column) =>
        column ? (
          <ColumnCell width="200px">
            <ExperimentAnnotationMeanCell
              annotationName="correctness"
              meanScore={row.meanScore}
              annotatedCount={row.annotatedCount}
              totalRunCount={12}
              config={experimentScoreConfigsByName.get("correctness")}
              hasDeltaSlot={column.delta !== "none"}
              baselineMeanScore={
                column.delta === "shown"
                  ? baseline.meanScores.correctness
                  : undefined
              }
            />
          </ColumnCell>
        ) : null
      }
    />
  ),
};
