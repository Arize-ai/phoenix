import { css } from "@emotion/react";
import type { Meta, StoryObj } from "@storybook/react";
import type { ReactNode } from "react";

import type { ExecutionState } from "@phoenix/components/core/types";
import { ExperimentAnnotationAggregates } from "@phoenix/components/experiment";

import {
  experimentScoreConfigs,
  experimentScoreFixtures,
  getExperimentScoreSummaries,
} from "../../constants/experimentScoreFixtures";
import { OptionGrid } from "../../utils/OptionGrid";

function ColumnHeader({ children }: { children: ReactNode }) {
  return (
    <div
      css={css`
        width: 420px;
      `}
    >
      {children}
    </div>
  );
}

const [compareExperiment, , , baseExperiment] = experimentScoreFixtures;

const executionStates: readonly ExecutionState[] = [
  "idle",
  "running",
  "complete",
];

/**
 * The evaluator averages in an experiment's column header on the compare
 * grid and in the playground: the name, the average and its change against
 * the base experiment on one line, over a bar in the evaluator's color on
 * its config's scale.
 */
const meta: Meta<typeof ExperimentAnnotationAggregates> = {
  title: "Domains/Experiments/Experiment Annotation Aggregates",
  tags: ["updated", "complete", "unreviewed"],
  component: ExperimentAnnotationAggregates,
  parameters: {
    layout: "centered",
    controls: { disable: true },
  },
};

export default meta;
type Story = StoryObj<typeof ExperimentAnnotationAggregates>;

export const Default: Story = {
  tags: ["!dev"],
  render: () => (
    <ColumnHeader>
      <ExperimentAnnotationAggregates
        executionState="complete"
        annotationConfigs={experimentScoreConfigs}
        annotationSummaries={getExperimentScoreSummaries(baseExperiment)}
      />
    </ColumnHeader>
  ),
};

export const ExecutionStates: Story = {
  name: "Execution States",
  tags: ["!dev"],
  parameters: { themeLayout: "column" },
  render: () => (
    <OptionGrid
      rows={executionStates.map((executionState) => ({
        label: executionState,
        code: true,
        executionState,
      }))}
      columns={[
        { label: "Base experiment", hasDeltas: false },
        { label: "Compared to base", hasDeltas: true },
      ]}
      alignRows="start"
      renderCell={(row, column) =>
        column ? (
          <ColumnHeader>
            <ExperimentAnnotationAggregates
              executionState={row.executionState}
              annotationConfigs={experimentScoreConfigs}
              annotationSummaries={getExperimentScoreSummaries(
                column.hasDeltas ? compareExperiment : baseExperiment
              )}
              baseAnnotationSummaries={
                column.hasDeltas
                  ? getExperimentScoreSummaries(baseExperiment)
                  : undefined
              }
            />
          </ColumnHeader>
        ) : null
      }
    />
  ),
};

/** The reference output column holds each evaluator's row, dimmed, with no values */
export const ReferenceColumn: Story = {
  name: "Reference Column",
  tags: ["!dev"],
  render: () => (
    <ColumnHeader>
      <ExperimentAnnotationAggregates
        executionState="idle"
        annotationConfigs={experimentScoreConfigs}
        isPlaceholder
      />
    </ColumnHeader>
  ),
};
