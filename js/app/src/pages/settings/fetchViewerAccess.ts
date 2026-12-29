import { fetchQuery, graphql } from "react-relay";
import type { IEnvironment } from "relay-runtime";

import RelayEnvironment from "@phoenix/RelayEnvironment";
import type { ViewerAccess } from "@phoenix/utils/viewerPermissionUtils";

import type { fetchViewerAccessQuery } from "./__generated__/fetchViewerAccessQuery.graphql";

const fetchViewerAccessGql = graphql`
  query fetchViewerAccessQuery {
    viewer {
      id
      role {
        name
      }
    }
  }
`;

/**
 * Resolves to what decides the viewer's permissions, for a route loader that
 * runs before the viewer context exists. It sends no request when the server
 * doesn't require sign-in.
 */
export async function fetchViewerAccess({
  environment = RelayEnvironment,
  isAuthenticationEnabled = window.Config.authenticationEnabled,
}: {
  environment?: IEnvironment;
  isAuthenticationEnabled?: boolean;
} = {}): Promise<ViewerAccess> {
  if (!isAuthenticationEnabled) {
    return { roleName: null, isAuthenticationEnabled };
  }
  const data = await fetchQuery<fetchViewerAccessQuery>(
    environment,
    fetchViewerAccessGql,
    {},
    { fetchPolicy: "store-or-network" }
  ).toPromise();
  return {
    roleName: data?.viewer?.role.name ?? null,
    isAuthenticationEnabled,
  };
}
