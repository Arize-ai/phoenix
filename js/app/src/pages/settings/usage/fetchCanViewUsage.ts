import { canViewUsage } from "@phoenix/utils/viewerPermissionUtils";

import { fetchViewerAccess } from "../fetchViewerAccess";

/**
 * Resolves to true when the viewer may read server-wide usage: an admin, or
 * anyone when authentication is disabled. This matches the server-side
 * IsAdminIfAuthEnabled permission on the usage fields.
 * @param params.environment - the Relay environment to read the viewer from
 * @param params.isAuthenticationEnabled - whether the server requires sign-in
 */
export async function fetchCanViewUsage(
  params?: Parameters<typeof fetchViewerAccess>[0]
): Promise<boolean> {
  return canViewUsage(await fetchViewerAccess(params));
}
