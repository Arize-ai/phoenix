import { getUserGroupMemberChanges, isLocalUserGroup } from "../userGroupUtils";

describe("getUserGroupMemberChanges", () => {
  it("adds new members and removes dropped ones", () => {
    expect(
      getUserGroupMemberChanges({
        initialMemberIds: ["u1", "u2"],
        memberIds: ["u2", "u3"],
      })
    ).toEqual({ addMemberIds: ["u3"], removeMemberIds: ["u1"] });
  });

  it("returns no changes when the members are the same", () => {
    expect(
      getUserGroupMemberChanges({
        initialMemberIds: ["u1", "u2"],
        memberIds: ["u2", "u1"],
      })
    ).toEqual({ addMemberIds: [], removeMemberIds: [] });
  });
});

describe("isLocalUserGroup", () => {
  it("is true only for groups managed in Phoenix", () => {
    expect(isLocalUserGroup("local")).toBe(true);
    expect(isLocalUserGroup("ldap")).toBe(false);
    expect(isLocalUserGroup("oauth2:google")).toBe(false);
  });
});
