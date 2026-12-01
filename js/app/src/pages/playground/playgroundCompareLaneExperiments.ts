type InstanceId = number;
type ExampleId = string;

type RowRunExperimentIds = Partial<
  Record<InstanceId, Partial<Record<ExampleId, string>>>
>;

type PlaygroundInstanceExperiment = {
  instanceId: InstanceId;
  /** The experiment of the instance's last run over the whole dataset */
  experimentId: string | null;
};

/**
 * The experiment each Playground instance has for one example, and which of
 * them the compare lane asks for. A row run gives an instance a separate
 * experiment for the rows it ran, so an instance's experiment differs by
 * example. The URL names the compare lane by experiment; that choice is
 * followed back to the instance the experiment belongs to, so the lane stays
 * on the same instance as the user moves between examples.
 * @param params.instances - the instances in display order, the first being the base lane
 * @param params.rowRunExperimentIds - the experiments of row runs, by instance and example
 * @param params.exampleId - the open example
 * @param params.requestedCompareLaneExperimentId - the experiment the URL asks the compare lane to show
 */
export function getPlaygroundCompareLaneExperiments({
  instances,
  rowRunExperimentIds,
  exampleId,
  requestedCompareLaneExperimentId,
}: {
  instances: readonly PlaygroundInstanceExperiment[];
  rowRunExperimentIds: RowRunExperimentIds;
  exampleId: ExampleId;
  requestedCompareLaneExperimentId: string | null;
}): {
  /** Each instance's experiment for the example, in the instances' order */
  experimentIds: (string | null)[];
  /** The requested instance's experiment for the example; null when the request names no instance */
  compareLaneExperimentId: string | null;
} {
  const experimentIds = instances.map(
    ({ instanceId, experimentId }) =>
      rowRunExperimentIds[instanceId]?.[exampleId] ?? experimentId
  );
  const requestedInstanceIndex =
    requestedCompareLaneExperimentId == null
      ? -1
      : instances.findIndex(
          ({ instanceId, experimentId }) =>
            experimentId === requestedCompareLaneExperimentId ||
            Object.values(rowRunExperimentIds[instanceId] ?? {}).includes(
              requestedCompareLaneExperimentId
            )
        );
  return {
    experimentIds,
    compareLaneExperimentId: experimentIds[requestedInstanceIndex] ?? null,
  };
}
