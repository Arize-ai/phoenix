import {
  DEFAULT_ACCESS_POLICY_FORM_VALUES,
  toCreateAccessPolicyInput,
} from "../accessPolicyFormUtils";

describe("toCreateAccessPolicyInput", () => {
  it("sends only the subject and project that the chosen options use", () => {
    const input = toCreateAccessPolicyInput({
      ...DEFAULT_ACCESS_POLICY_FORM_VALUES,
      subjectKind: "user",
      userRoleId: "role-left-over-from-an-earlier-choice",
      userId: "user-1",
      permissionSetId: "permission-set-1",
      resourceScope: "oneProject",
      projectId: "project-1",
    });
    expect(input).toEqual({
      subject: { userId: "user-1" },
      permissionSetId: "permission-set-1",
      resourceType: "PROJECTS",
      projectId: "project-1",
      name: null,
      description: null,
    });
  });

  it("covers every project and everyone, and trims the name and description", () => {
    const input = toCreateAccessPolicyInput({
      ...DEFAULT_ACCESS_POLICY_FORM_VALUES,
      subjectKind: "everyone",
      permissionSetId: "permission-set-1",
      resourceScope: "allProjects",
      projectId: "project-left-over-from-an-earlier-choice",
      name: "  Everyone reads  ",
      description: "   ",
    });
    expect(input.subject).toEqual({ everyone: true });
    expect(input.projectId).toBeNull();
    expect(input.name).toBe("Everyone reads");
    expect(input.description).toBeNull();
  });

  it("grants a role", () => {
    const input = toCreateAccessPolicyInput({
      ...DEFAULT_ACCESS_POLICY_FORM_VALUES,
      subjectKind: "role",
      userRoleId: "role-1",
      permissionSetId: "permission-set-1",
    });
    expect(input.subject).toEqual({ userRoleId: "role-1" });
  });
});
