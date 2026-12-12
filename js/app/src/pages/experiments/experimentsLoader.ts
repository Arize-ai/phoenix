import { loadQuery } from "react-relay";
import { createContext } from "react-router";
import type {
  LoaderFunctionArgs,
  ShouldRevalidateFunction,
} from "react-router";
import { Observable } from "relay-runtime";
import invariant from "tiny-invariant";

import { EXPERIMENT_FILTER_CONDITION_PARAM } from "@phoenix/constants/searchParams";
import environment from "@phoenix/RelayEnvironment";
import { readFilterConditionParam } from "@phoenix/utils/filterConditionUtils";

import type { ExperimentsPageQuery } from "./__generated__/ExperimentsPageQuery.graphql";
import { validateExperimentFilterCondition } from "./experimentFilterValidation";
import { ExperimentsPageQueryNode } from "./ExperimentsPage";

export type ExperimentUrlFilter = {
  condition: string;
  validation: Awaited<
    ReturnType<typeof validateExperimentFilterCondition>
  > | null;
};

export const committedExperimentLocationContext = createContext<{
  datasetId: string | undefined;
  search: string;
} | null>(null);

export async function experimentsLoader({
  context,
  params,
  request,
}: LoaderFunctionArgs) {
  const { datasetId } = params;
  invariant(datasetId, "datasetId is required to view experiments");
  const condition = readFilterConditionParam(
    new URL(request.url).searchParams,
    EXPERIMENT_FILTER_CONDITION_PARAM
  );
  const validation = await validateExperimentFilterCondition({
    condition,
    datasetId,
  }).catch(() => null);
  request.signal.throwIfAborted();

  const variables = {
    datasetId,
    experimentFilterCondition:
      condition && validation?.isValid ? condition : null,
  };
  const previousLocation = context.get(committedExperimentLocationContext);
  const previousCondition =
    previousLocation?.datasetId === datasetId
      ? readFilterConditionParam(
          new URLSearchParams(previousLocation.search),
          EXPERIMENT_FILTER_CONDITION_PARAM
        )
      : "";
  // A clear also changes the rows. Only entry to an unfiltered table can
  // fall through to Suspense while the query loads.
  const shouldWaitForRows = Boolean(
    variables.experimentFilterCondition ||
    (previousCondition && previousCondition !== condition)
  );
  const queryRef = loadQuery<ExperimentsPageQuery>(
    environment,
    ExperimentsPageQueryNode,
    variables,
    { fetchPolicy: shouldWaitForRows ? "network-only" : "store-and-network" }
  );
  const { signal } = request;
  const disposeQuery = () => queryRef.dispose();
  signal.addEventListener("abort", disposeQuery, { once: true });
  const { source } = queryRef;
  if (shouldWaitForRows && source) {
    try {
      await Observable.create((sink) => {
        const abort = () => sink.error(signal.reason);
        signal.addEventListener("abort", abort, { once: true });
        const subscription = source.subscribe(sink);
        return () => {
          signal.removeEventListener("abort", abort);
          subscription.unsubscribe();
        };
      }).toPromise();
    } catch (error) {
      signal.removeEventListener("abort", disposeQuery);
      disposeQuery();
      throw error;
    }
  }

  const urlFilter: ExperimentUrlFilter = { condition, validation };
  return { queryRef, urlFilter };
}

export const revalidateExperiments: ShouldRevalidateFunction = ({
  currentParams,
  nextParams,
  currentUrl,
  nextUrl,
  formMethod,
  defaultShouldRevalidate,
}) => {
  if (formMethod || currentUrl.href === nextUrl.href) {
    return defaultShouldRevalidate;
  }
  return (
    currentParams.datasetId !== nextParams.datasetId ||
    readFilterConditionParam(
      currentUrl.searchParams,
      EXPERIMENT_FILTER_CONDITION_PARAM
    ) !==
      readFilterConditionParam(
        nextUrl.searchParams,
        EXPERIMENT_FILTER_CONDITION_PARAM
      )
  );
};
