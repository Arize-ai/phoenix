/**
 * What decides a viewer's permissions: their role, and whether the server
 * requires sign-in at all.
 */
export type ViewerAccess = {
  /** The viewer's role, or null when nobody is signed in. */
  roleName: string | null;
  isAuthenticationEnabled: boolean;
};

/**
 * Whether the viewer is a signed-in admin. This matches the server-side
 * IsAdmin permission.
 */
export function isAuthenticatedAdmin({
  roleName,
  isAuthenticationEnabled,
}: ViewerAccess): boolean {
  return isAuthenticationEnabled && roleName === "ADMIN";
}

/**
 * Whether the viewer is an admin or authentication is disabled. This matches
 * the server-side IsAdminIfAuthEnabled permission.
 */
export function isAdminOrAuthDisabled(viewerAccess: ViewerAccess): boolean {
  return (
    !viewerAccess.isAuthenticationEnabled || isAuthenticatedAdmin(viewerAccess)
  );
}

/**
 * Whether the viewer can modify entities in the application.
 */
export function canModifyEntities({
  roleName,
}: Pick<ViewerAccess, "roleName">): boolean {
  return roleName !== "VIEWER";
}

/**
 * Whether the viewer can see sandbox settings. Members can view sandbox
 * providers and configs (and select them for evaluators) even though only
 * admins can modify them.
 */
export function canViewSandboxes(viewerAccess: ViewerAccess): boolean {
  return canModifyEntities(viewerAccess);
}

/**
 * Whether the viewer can read server-wide usage.
 */
export function canViewUsage(viewerAccess: ViewerAccess): boolean {
  return isAdminOrAuthDisabled(viewerAccess);
}
