import type {
  PlaygroundNormalizedInstance,
  PlaygroundState,
  PlaygroundUsageTotals,
} from "./types";

/**
 * Curried selector to get an instance by id
 * @param instanceId
 * @returns selector function that returns the instance for the given id
 */
export const selectPlaygroundInstance =
  (instanceId: number) => (state: PlaygroundState) =>
    state.instances.find((instance) => instance.id === instanceId);

/**
 * Curried selector to get all messages for a given instance
 * @param instanceId
 * @returns selector function that returns all messages for the given instance
 */
export const selectPlaygroundInstanceMessages =
  (instanceId: number) => (state: PlaygroundState) => {
    const instance = selectPlaygroundInstance(instanceId)(state);
    if (!instance) {
      return [];
    }
    if (instance.template.__type !== "chat") {
      return [];
    }
    return instance.template.messageIds.map(
      (id) => state.allInstanceMessages[id]
    );
  };

/**
 * Curried selector to get a message of a given id
 * @param messageId
 * @returns selector function that returns the message for the given id
 */
export const selectPlaygroundInstanceMessage =
  (messageId: number) => (state: PlaygroundState) => {
    return state.allInstanceMessages[messageId];
  };

/**
 * Curried selector to get the decision prompt for a given instance
 * @param instanceId
 * @returns selector function that returns the decision prompt for the given instance, if it has one
 */
export const selectPlaygroundInstanceDecisionPrompt =
  (instanceId: number) => (state: PlaygroundState) => {
    const decisionPromptId =
      selectPlaygroundInstance(instanceId)(state)?.decisionPromptId;
    if (decisionPromptId == null) {
      return undefined;
    }
    return state.allInstanceDecisionPrompts[decisionPromptId];
  };

/**
 * Every instance alongside its decision prompt, for helpers that read an
 * instance's decision prompt with the rest of the instance. It builds new objects on
 * each call, so derive a value from it inside a selector rather than
 * subscribing to it.
 */
export const getPlaygroundInstancesWithDecisionPrompts = (
  state: Pick<PlaygroundState, "instances" | "allInstanceDecisionPrompts">
) =>
  state.instances.map((instance) => ({
    ...instance,
    decisionPrompt:
      instance.decisionPromptId != null
        ? state.allInstanceDecisionPrompts[instance.decisionPromptId]
        : undefined,
  }));

/**
 * Running totals of every run's cost and tokens in this playground session.
 * A run that reported no cost or no token count is left out of that metric's
 * total, so an unpriced model does not read as free.
 *
 * Scans the whole ledger, so call it when the ledger changes rather than
 * subscribing with it: the store also writes on every streamed token.
 */
export const selectSessionUsageTotals = (
  state: Pick<PlaygroundState, "sessionRunUsageBySpanId">
): PlaygroundUsageTotals => {
  const totals: PlaygroundUsageTotals = {
    costSum: 0,
    costCount: 0,
    tokenCountSum: 0,
    tokenCountCount: 0,
  };
  for (const usage of Object.values(state.sessionRunUsageBySpanId)) {
    if (usage.cost != null) {
      totals.costSum += usage.cost;
      totals.costCount += 1;
    }
    if (usage.tokenCount != null) {
      totals.tokenCountSum += usage.tokenCount;
      totals.tokenCountCount += 1;
    }
  }
  return totals;
};

/**
 * Equality for `state.instances` that ignores each instance's
 * `experimentRunProgress`. Every streamed run event bumps a counter there and
 * replaces the array, so a subscriber that only reads the instances' shape —
 * what the tasks are, which are running, which experiment each produced —
 * would otherwise re-render, and rebuild everything hanging off it, once per
 * event. Pair it with a selector of `state.instances`; the array handed back
 * may carry stale progress counters, so read progress through its own
 * selector instead.
 */
export function arePlaygroundInstancesEqualExceptProgress(
  left: ReadonlyArray<PlaygroundNormalizedInstance>,
  right: ReadonlyArray<PlaygroundNormalizedInstance>
): boolean {
  if (left === right) {
    return true;
  }

  if (left.length !== right.length) {
    return false;
  }

  return left.every((instance, index) =>
    isInstanceEqualExceptProgress(instance, right[index])
  );
}

function isInstanceEqualExceptProgress(
  left: PlaygroundNormalizedInstance,
  right: PlaygroundNormalizedInstance
): boolean {
  if (left === right) {
    return true;
  }

  const keys = new Set([...Object.keys(left), ...Object.keys(right)]);
  keys.delete("experimentRunProgress");

  for (const key of keys) {
    if (
      left[key as keyof PlaygroundNormalizedInstance] !==
      right[key as keyof PlaygroundNormalizedInstance]
    ) {
      return false;
    }
  }

  return true;
}
