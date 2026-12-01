import { css } from "@emotion/react";

import {
  Card,
  CopyToClipboardButton,
  Flex,
  IDBadge,
} from "@phoenix/components";
import { JSONBlock } from "@phoenix/components/code";
import { isObject } from "@phoenix/typeUtils";

import { ExperimentCompareLaneEmpty } from "./ExperimentCompareLaneEmpty";
import { getMissingRunMessage } from "./experimentCompareLaneRuns";
import type { CompareLane } from "./experimentCompareLaneTypes";
import { useCompareLaneRun } from "./useExperimentCompareLaneRunGroup";

const identifiersCSS = css`
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  align-items: center;
  column-gap: var(--global-dimension-size-200);
  row-gap: var(--global-dimension-size-100);
  margin: 0;
  padding: var(--global-dimension-size-150) var(--global-dimension-size-200);

  .experiment-compare-lane-metadata__identifier {
    display: contents;
  }
  .experiment-compare-lane-metadata__term {
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-s);
  }
  .experiment-compare-lane-metadata__value {
    display: flex;
    min-width: 0;
    margin: 0;
  }
`;

/**
 * A lane's Metadata cell: the shown run's identifiers, then the experiment's
 * metadata when it has any.
 */
export function ExperimentCompareLaneMetadata({
  exampleId,
  lane,
}: {
  exampleId: string;
  lane: CompareLane;
}) {
  const { runState } = useCompareLaneRun({ exampleId, lane });
  const experimentMetadata = lane.experiment.metadata;
  const experimentMetadataText = JSON.stringify(experimentMetadata, null, 2);
  const hasExperimentMetadata =
    isObject(experimentMetadata) && Object.keys(experimentMetadata).length > 0;
  return (
    <Flex direction="column" gap="size-100">
      {runState.type === "completed" || runState.type === "errored" ? (
        <Card title="Run Metadata">
          <dl
            className="experiment-compare-lane-metadata__identifiers"
            css={identifiersCSS}
          >
            <div className="experiment-compare-lane-metadata__identifier">
              <dt className="experiment-compare-lane-metadata__term">Run ID</dt>
              <dd className="experiment-compare-lane-metadata__value">
                <IDBadge
                  id={runState.run.id}
                  variant="quiet"
                  tooltipText="Copy run ID"
                />
              </dd>
            </div>
            {runState.run.trace != null ? (
              <div className="experiment-compare-lane-metadata__identifier">
                <dt className="experiment-compare-lane-metadata__term">
                  Trace ID
                </dt>
                <dd className="experiment-compare-lane-metadata__value">
                  <IDBadge
                    id={runState.run.trace.traceId}
                    variant="quiet"
                    tooltipText="Copy trace ID"
                  />
                </dd>
              </div>
            ) : null}
          </dl>
        </Card>
      ) : (
        <ExperimentCompareLaneEmpty
          message={getMissingRunMessage(runState.type)}
        />
      )}
      {hasExperimentMetadata ? (
        <Card
          title="Experiment Metadata"
          extra={<CopyToClipboardButton text={experimentMetadataText} />}
        >
          <JSONBlock value={experimentMetadataText} />
        </Card>
      ) : null}
    </Flex>
  );
}
