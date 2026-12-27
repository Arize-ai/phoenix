import type { PreloadedQuery } from "react-relay";
import { fetchQuery, graphql, loadQuery } from "react-relay";
import type { LoaderFunctionArgs } from "react-router";
import { redirect, replace } from "react-router";

import RelayEnvironment from "@phoenix/RelayEnvironment";
import { appPreferencesStore } from "@phoenix/store/preferencesStore";

import type { dashboardsLoaderQuery as DashboardsLoaderQuery } from "./__generated__/dashboardsLoaderQuery.graphql";
import type { dashboardsLoaderRememberedProjectQuery } from "./__generated__/dashboardsLoaderRememberedProjectQuery.graphql";

/**
 * The query for the dashboards loader.
 */
export const dashboardsLoaderQuery = graphql`
  query dashboardsLoaderQuery($hasSelectedProject: Boolean!, $projectId: ID!) {
    ...ProjectMenu_projects
      @arguments(
        hasSelectedProject: $hasSelectedProject
        selectedProjectId: $projectId
      )
  }
`;

export async function dashboardsLoader({
  params,
  request,
}: LoaderFunctionArgs): Promise<DashboardsLoaderData | Response> {
  const { lastSelectedDashboardProjectId } = appPreferencesStore.getState();
  if (!params.projectId && lastSelectedDashboardProjectId) {
    try {
      await fetchQuery<dashboardsLoaderRememberedProjectQuery>(
        RelayEnvironment,
        graphql`
          query dashboardsLoaderRememberedProjectQuery($id: ID!) {
            node(id: $id) {
              __typename
              id
            }
          }
        `,
        { id: lastSelectedDashboardProjectId },
        { fetchPolicy: "network-only" }
      ).toPromise();
      request.signal.throwIfAborted();
      const isCurrentPage =
        new URL(request.url).pathname === window.location.pathname;
      const redirectToProject = isCurrentPage ? replace : redirect;
      return redirectToProject(
        `/dashboards/projects/${lastSelectedDashboardProjectId}`
      );
    } catch (error) {
      request.signal.throwIfAborted();
      if (
        !(error instanceof Error) ||
        !error.message.includes(
          `Unknown node: ${lastSelectedDashboardProjectId}`
        )
      ) {
        throw error;
      }
      const preferences = appPreferencesStore.getState();
      if (
        preferences.lastSelectedDashboardProjectId ===
        lastSelectedDashboardProjectId
      ) {
        preferences.setLastSelectedDashboardProjectId(undefined);
      }
    }
  }

  const projectId = params.projectId ?? "";
  const queryRef = loadQuery<DashboardsLoaderQuery>(
    RelayEnvironment,
    dashboardsLoaderQuery,
    {
      hasSelectedProject: Boolean(params.projectId),
      projectId,
    },
    { fetchPolicy: "network-only" }
  );

  return { queryRef };
}

export type DashboardsLoaderData = {
  queryRef: PreloadedQuery<DashboardsLoaderQuery>;
};
