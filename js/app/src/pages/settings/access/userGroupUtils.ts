const LOCAL_USER_GROUP_PROVIDER = "local";

/**
 * Groups synced from an identity provider are changed there, not in Phoenix.
 */
export function isLocalUserGroup(provider: string): boolean {
  return provider === LOCAL_USER_GROUP_PROVIDER;
}

export function getUserGroupMemberChanges({
  initialMemberIds,
  memberIds,
}: {
  initialMemberIds: readonly string[];
  memberIds: readonly string[];
}): { addMemberIds: string[]; removeMemberIds: string[] } {
  const initialMemberIdSet = new Set(initialMemberIds);
  const memberIdSet = new Set(memberIds);
  return {
    addMemberIds: [...memberIdSet].filter((id) => !initialMemberIdSet.has(id)),
    removeMemberIds: [...initialMemberIdSet].filter(
      (id) => !memberIdSet.has(id)
    ),
  };
}
