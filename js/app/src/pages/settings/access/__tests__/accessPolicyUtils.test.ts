import {
  createEmptyAccessPolicyDraft,
  describeIncludedPermissions,
  formatGroupProvider,
  getAccessVerb,
  getAccessVerbPhrase,
  listUsersMatchingSubject,
  parseAccessPolicyDraft,
} from "../accessPolicyUtils";

const USERS = [
  { id: "user-1", roleId: "role-member" },
  { id: "user-2", roleId: "role-viewer" },
  { id: "user-3", roleId: "role-member" },
];

describe("parseAccessPolicyDraft", () => {
  it("names the first missing answer", () => {
    const draft = createEmptyAccessPolicyDraft({ permissionSetId: null });
    expect(parseAccessPolicyDraft(draft)).toEqual({
      ok: false,
      problem: "Choose who gets access.",
    });
    expect(
      parseAccessPolicyDraft({ ...draft, subject: { kind: "everyone" } })
    ).toEqual({ ok: false, problem: "Choose what they can do." });
    expect(
      parseAccessPolicyDraft({
        ...draft,
        subject: { kind: "everyone" },
        permissionSetId: "set-1",
        scope: { kind: "oneProject", projectId: null },
      })
    ).toEqual({ ok: false, problem: "Choose a project." });
  });

  it("sends only the chosen subject and project, and drops blank text", () => {
    expect(
      parseAccessPolicyDraft({
        subject: { kind: "role", userRoleId: "role-member" },
        permissionSetId: "set-1",
        scope: { kind: "oneProject", projectId: "project-1" },
        name: "  Members view one project  ",
        description: "   ",
      })
    ).toEqual({
      ok: true,
      input: {
        subject: { userRoleId: "role-member" },
        permissionSetId: "set-1",
        resourceType: "PROJECTS",
        projectId: "project-1",
        name: "Members view one project",
        description: null,
      },
    });
    expect(
      parseAccessPolicyDraft({
        ...createEmptyAccessPolicyDraft({ permissionSetId: "set-1" }),
        subject: { kind: "everyone" },
      })
    ).toEqual({
      ok: true,
      input: {
        subject: { everyone: true },
        permissionSetId: "set-1",
        resourceType: "PROJECTS",
        projectId: null,
        name: null,
        description: null,
      },
    });
  });

  it("sends a group subject by its id", () => {
    expect(
      parseAccessPolicyDraft({
        ...createEmptyAccessPolicyDraft({ permissionSetId: "set-1" }),
        subject: { kind: "group", userGroupId: "group-1" },
      })
    ).toMatchObject({
      ok: true,
      input: { subject: { userGroupId: "group-1" } },
    });
  });
});

describe("getAccessVerb", () => {
  it("reads the highest permission in the set", () => {
    expect(getAccessVerb(["READ"])).toBe("view");
    expect(getAccessVerb(["READ", "WRITE"])).toBe("edit");
    expect(getAccessVerb(["READ", "MANAGE_ACCESS"])).toBe("manage");
  });
});

describe("describeIncludedPermissions", () => {
  it("lists what a set includes and leaves out", () => {
    expect(describeIncludedPermissions(["READ"])).toBe(
      "Includes view. Not edit and manage access."
    );
    expect(describeIncludedPermissions(["READ", "WRITE"])).toBe(
      "Includes view and edit. Not manage access."
    );
    expect(
      describeIncludedPermissions(["READ", "WRITE", "MANAGE_ACCESS"])
    ).toBe("Includes view, edit and manage access.");
  });
});

describe("listUsersMatchingSubject", () => {
  it("matches users by subject, and can't tell for a group", () => {
    expect(
      listUsersMatchingSubject({ subject: { kind: "everyone" }, users: USERS })
    ).toEqual(USERS);
    expect(
      listUsersMatchingSubject({
        subject: { kind: "role", userRoleId: "role-member" },
        users: USERS,
      })?.map((user) => user.id)
    ).toEqual(["user-1", "user-3"]);
    expect(
      listUsersMatchingSubject({
        subject: { kind: "user", userId: "user-2" },
        users: USERS,
      })?.map((user) => user.id)
    ).toEqual(["user-2"]);
    expect(
      listUsersMatchingSubject({
        subject: { kind: "group", userGroupId: "group-1" },
        users: USERS,
      })
    ).toBeNull();
  });
});

describe("getAccessVerbPhrase", () => {
  it("reads manage as managing access to a project", () => {
    expect(getAccessVerbPhrase("view")).toBe("view");
    expect(getAccessVerbPhrase("edit")).toBe("edit");
    expect(getAccessVerbPhrase("manage")).toBe("manage access to");
  });
});

describe("formatGroupProvider", () => {
  it("names where a group's members come from", () => {
    expect(formatGroupProvider("local")).toBe("Phoenix");
    expect(formatGroupProvider("ldap")).toBe("LDAP");
    expect(formatGroupProvider("oauth2:google")).toBe("Google");
  });
});
