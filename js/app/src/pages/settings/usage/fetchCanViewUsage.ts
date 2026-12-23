import { fetchQuery, graphql } from "react-relay";
import type { IEnvironment } from "relay-runtime";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { fetchCanViewUsageQuery } from "./__generated__/fetchCanViewUsageQuery.graphql";

const fetchCanViewUsageGql = graphql`
  query fetchCanViewUsageQuery {
    viewer {
      id
      role {
        name
      }
    }
  }
`;

/**
 * Resolves to true when the viewer may read server-wide usage: an admin, or
 * anyone when authentication is disabled. This matches the server-side
 * IsAdminIfAuthEnabled permission on the usage fields.
 * @param params.environment - the Relay environment to read the viewer from
 * @param params.isAuthenticationEnabled - whether the server requires sign-in
 */
export async function fetchCanViewUsage({
  environment = RelayEnvironment,
  isAuthenticationEnabled = window.Config.authenticationEnabled,
}: {
  environment?: IEnvironment;
  isAuthenticationEnabled?: boolean;
} = {}): Promise<boolean> {
  if (!isAuthenticationEnabled) {
    return true;
  }
  const data = await fetchQuery<fetchCanViewUsageQuery>(
    environment,
    fetchCanViewUsageGql,
    {},
    { fetchPolicy: "store-or-network" }
  ).toPromise();
  return data?.viewer?.role.name === "ADMIN";
}
