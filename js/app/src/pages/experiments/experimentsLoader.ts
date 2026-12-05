import type {
  LoaderFunctionArgs,
  ShouldRevalidateFunction,
} from "react-router";
import { fetchQuery } from "relay-runtime";
import invariant from "tiny-invariant";

import { EXPERIMENT_FILTER_CONDITION_PARAM } from "@phoenix/constants/searchParams";
import { readFilterConditionParam } from "@phoenix/pages/project/filterConditionParam";
import environment from "@phoenix/RelayEnvironment";

import type { ExperimentsPageQuery } from "./__generated__/ExperimentsPageQuery.graphql";
import { validateExperimentFilterCondition } from "./experimentFilterValidation";
import { ExperimentsPageQueryNode } from "./ExperimentsPage";

export type ExperimentUrlFilter = {
  condition: string;
  validation: Awaited<
    ReturnType<typeof validateExperimentFilterCondition>
  > | null;
};

export async function experimentsLoader({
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
  await fetchQuery<ExperimentsPageQuery>(
    environment,
    ExperimentsPageQueryNode,
    variables
  ).toPromise();

  const urlFilter: ExperimentUrlFilter = { condition, validation };
  return { variables, urlFilter };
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
