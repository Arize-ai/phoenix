import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  commitMutation,
  graphql,
  RelayEnvironmentProvider,
  useLazyLoadQuery,
} from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { DEFAULT_RETENTION_POLICY_NAME } from "@phoenix/constants";
import { PreferencesProvider } from "@phoenix/contexts";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";
import type { RetentionPolicyProjectsPatchMutation } from "@phoenix/pages/settings/__generated__/RetentionPolicyProjectsPatchMutation.graphql";
import RetentionPolicyProjectsPatchMutationNode from "@phoenix/pages/settings/__generated__/RetentionPolicyProjectsPatchMutation.graphql";
import { RetentionPoliciesTable } from "@phoenix/pages/settings/RetentionPoliciesTable";

import { UsageByProjectCard } from "../UsageByProjectCard";
import { UsageStats } from "../UsageStats";
import type { UsageByProjectCardTestQuery } from "./__generated__/UsageByProjectCardTestQuery.graphql";

installTestMatchMedia();

type MockEnvironment = ReturnType<typeof createMockEnvironment>;

const KEEP_FOREVER_RULE = {
  __typename: "TraceRetentionRuleMaxDays",
  maxDays: 0,
};
const DEFAULT_POLICY = {
  id: "policy-default",
  name: DEFAULT_RETENTION_POLICY_NAME,
  cronExpression: "0 0 * * 0",
  rule: KEEP_FOREVER_RULE,
};
const WEEKLY_POLICY = {
  id: "policy-weekly",
  name: "Weekly",
  cronExpression: "0 0 * * 0",
  rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 7 },
};
const NEW_POLICY = {
  id: "policy-new",
  name: "New Policy",
  cronExpression: "0 0 * * 0",
  rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 400 },
};

type MockPolicy = typeof DEFAULT_POLICY;

const PERIOD_START = "2026-11-01T00:00:00Z";
const OLD_TRACE_START_TIME = "2020-01-01T00:00:00Z";

function makeProject({
  id,
  policy,
  startTime = null,
}: {
  id: string;
  policy: MockPolicy;
  startTime?: string | null;
}) {
  return {
    __typename: "Project",
    id,
    name: id,
    gradientStartColor: "#000000",
    gradientEndColor: "#ffffff",
    recordCount: 10,
    startTime,
    traceRetentionPolicy: {
      id: policy.id,
      name: policy.name,
      rule: policy.rule,
    },
  };
}

/** Policies with the projects each one holds, as the server lists them. */
function makePolicies(
  policies: {
    policy: MockPolicy;
    projectIds: string[];
    projectCount?: number;
  }[]
) {
  return {
    edges: policies.map(({ policy, projectIds, projectCount }) => ({
      node: {
        __typename: "ProjectTraceRetentionPolicy",
        ...policy,
        projectCount: projectCount ?? projectIds.length,
        projects: {
          edges: projectIds.map((projectId) => ({
            node: makeProject({ id: projectId, policy }),
          })),
        },
      },
    })),
  };
}

function UsageByProjectCardHarness() {
  const data = useLazyLoadQuery<UsageByProjectCardTestQuery>(
    graphql`
      query UsageByProjectCardTestQuery($timeRange: TimeRange!)
      @relay_test_operation {
        ...UsageByProjectCard_query @arguments(timeRange: $timeRange)
        ...RetentionPoliciesTable_policies
        ...UsageStats_query
          @arguments(
            spanCountTimeRange: $timeRange
            timeBinConfig: { scale: DAY }
          )
      }
    `,
    { timeRange: { start: PERIOD_START } }
  );
  return (
    <>
      <UsageStats
        query={data}
        numDays={30}
        currentStart={new Date(PERIOD_START)}
      />
      <UsageByProjectCard query={data} numDays={30} />
      <RetentionPoliciesTable query={data} />
    </>
  );
}

let container: HTMLDivElement;
let root: Root;
let originalAuthenticationEnabled: boolean;

beforeEach(() => {
  originalAuthenticationEnabled = window.Config.authenticationEnabled;
  window.Config.authenticationEnabled = false;
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
  window.Config.authenticationEnabled = originalAuthenticationEnabled;
});

async function renderCard({
  environment,
  alphaStartTime = null,
  policies = makePolicies([
    { policy: DEFAULT_POLICY, projectIds: ["alpha"] },
    { policy: WEEKLY_POLICY, projectIds: ["beta"] },
  ]),
}: {
  environment: MockEnvironment;
  alphaStartTime?: string | null;
  policies?: ReturnType<typeof makePolicies>;
}) {
  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <PreferencesProvider>
            <MemoryRouter>
              <Suspense fallback="Loading">
                <UsageByProjectCardHarness />
              </Suspense>
            </MemoryRouter>
          </PreferencesProvider>
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
  await act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        Query: () => ({
          projects: {
            pageInfo: { hasNextPage: false },
            edges: [
              {
                node: makeProject({
                  id: "alpha",
                  policy: DEFAULT_POLICY,
                  startTime: alphaStartTime,
                }),
              },
              { node: makeProject({ id: "beta", policy: WEEKLY_POLICY }) },
            ],
          },
          projectTraceRetentionPolicies: policies,
          defaultProjectTraceRetentionPolicy: {
            ...DEFAULT_POLICY,
            projectCount: 1,
          },
          dbTableStats: [],
          spanCountTimeSeries: { data: [] },
        }),
      })
    );
  });
}

function getProjectRow(projectName: string): HTMLTableRowElement {
  const card = [...container.querySelectorAll("h3")]
    .find((heading) => heading.textContent === "Projects")
    ?.closest("section");
  const row = [...(card?.querySelectorAll("tbody tr") ?? [])].find(
    (candidate) =>
      candidate.querySelector("td")?.textContent?.includes(projectName)
  );
  if (!(row instanceof HTMLTableRowElement)) {
    throw new Error(`Missing the Projects row of ${projectName}`);
  }
  return row;
}

function queryPolicyMenuButton(projectName: string) {
  return getProjectRow(projectName).querySelector<HTMLButtonElement>(
    `button[aria-label^="Retention policy for ${projectName}"]`
  );
}

async function choosePolicyMenuItem({
  user,
  projectName,
  itemText,
}: {
  user: ReturnType<typeof userEvent.setup>;
  projectName: string;
  itemText: string;
}) {
  const menuButton = queryPolicyMenuButton(projectName);
  if (!menuButton) throw new Error(`Missing policy menu of ${projectName}`);
  await act(() => user.click(menuButton));
  const menuItem = [
    ...document.querySelectorAll<HTMLElement>('[role^="menuitem"]'),
  ].find((item) => item.textContent?.includes(itemText));
  if (!menuItem) throw new Error(`Missing menu item ${itemText}`);
  await act(() => user.click(menuItem));
}

function queryDialog(title: string) {
  return [...document.querySelectorAll('[role="dialog"]')].find((dialog) =>
    dialog.textContent?.includes(title)
  );
}

function resolveWithAlphaOnWeekly(environment: MockEnvironment) {
  return act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        Query: () => ({
          projectTraceRetentionPolicies: makePolicies([
            { policy: DEFAULT_POLICY, projectIds: [] },
            { policy: WEEKLY_POLICY, projectIds: ["alpha", "beta"] },
          ]),
        }),
      })
    );
  });
}

describe("UsageByProjectCard", () => {
  it("offers no policy menu to a viewer who cannot manage retention policies", async () => {
    window.Config.authenticationEnabled = true;
    const environment = createMockEnvironment();
    await renderCard({ environment });

    expect(queryPolicyMenuButton("alpha")).toBeNull();
    expect(getProjectRow("alpha").textContent).toContain(
      DEFAULT_RETENTION_POLICY_NAME
    );
  });

  it("assigns an existing policy to a project without traces and updates its row", async () => {
    const environment = createMockEnvironment();
    const user = userEvent.setup();
    await renderCard({ environment });

    await choosePolicyMenuItem({
      user,
      projectName: "alpha",
      itemText: "Weekly",
    });

    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.node.params.name).toBe(
      "UsageByProjectCardAssignPolicyMutation"
    );
    expect(operation.request.variables.input).toEqual({
      id: WEEKLY_POLICY.id,
      addProjects: ["alpha"],
    });
    await resolveWithAlphaOnWeekly(environment);

    expect(getProjectRow("alpha").textContent).toContain("Weekly");
    expect(getProjectRow("alpha").textContent).not.toContain("Infinite");
  });

  it("shows a failed assignment in the card until the next attempt", async () => {
    const environment = createMockEnvironment();
    const user = userEvent.setup();
    await renderCard({ environment });

    await choosePolicyMenuItem({
      user,
      projectName: "alpha",
      itemText: "Weekly",
    });
    await act(async () => {
      environment.mock.rejectMostRecentOperation(
        new Error(
          `Error fetching GraphQL query 'UsageByProjectCardAssignPolicyMutation' with variables '{}': [{"message":"The policy no longer exists."}]`
        )
      );
    });

    expect(container.textContent).toContain("Failed to assign policy");
    expect(container.textContent).toContain("The policy no longer exists.");
    expect(getProjectRow("alpha").textContent).toContain(
      DEFAULT_RETENTION_POLICY_NAME
    );

    await choosePolicyMenuItem({
      user,
      projectName: "alpha",
      itemText: "Weekly",
    });

    expect(container.textContent).not.toContain("Failed to assign policy");
  });

  it("confirms before assigning a policy that can delete the project's traces", async () => {
    const environment = createMockEnvironment();
    const user = userEvent.setup();
    await renderCard({ environment, alphaStartTime: OLD_TRACE_START_TIME });
    const numOperationsBefore = environment.mock.getAllOperations().length;

    await choosePolicyMenuItem({
      user,
      projectName: "alpha",
      itemText: "Weekly",
    });

    const dialog = queryDialog("Assign Weekly to alpha");
    expect(dialog?.textContent).toContain("Weekly keeps 7 days.");
    expect(environment.mock.getAllOperations()).toHaveLength(
      numOperationsBefore
    );

    const assignButton = [...(dialog?.querySelectorAll("button") ?? [])].find(
      (button) => button.textContent === "Assign policy"
    );
    if (!assignButton) throw new Error("Missing Assign policy button");
    await act(() => user.click(assignButton));

    expect(
      environment.mock.getMostRecentOperation().request.variables.input
    ).toEqual({ id: WEEKLY_POLICY.id, addProjects: ["alpha"] });
    await resolveWithAlphaOnWeekly(environment);
    expect(queryDialog("Assign Weekly to alpha")).toBeUndefined();
    expect(getProjectRow("alpha").textContent).toContain("Weekly");
  });

  it("creates a policy applied to the project and updates its row", async () => {
    const environment = createMockEnvironment();
    const user = userEvent.setup();
    await renderCard({ environment });

    await choosePolicyMenuItem({
      user,
      projectName: "alpha",
      itemText: "New policy",
    });
    const dialog = queryDialog("New Retention Policy");
    expect(dialog?.textContent).toContain("Applies to alpha");
    const createButton = [...(dialog?.querySelectorAll("button") ?? [])].find(
      (button) => button.textContent === "Create"
    );
    if (!createButton) throw new Error("Missing Create button");
    await act(() => user.click(createButton));

    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.variables.input.addProjects).toEqual(["alpha"]);
    await act(async () => {
      environment.mock.resolve(
        operation,
        MockPayloadGenerator.generate(operation, {
          ProjectTraceRetentionPolicy: () => ({
            ...NEW_POLICY,
            projectCount: 1,
            projects: makePolicies([
              { policy: NEW_POLICY, projectIds: ["alpha"] },
            ]).edges[0].node.projects,
          }),
          Query: () => ({
            projectTraceRetentionPolicies: makePolicies([
              { policy: DEFAULT_POLICY, projectIds: [] },
              { policy: WEEKLY_POLICY, projectIds: ["beta"] },
              { policy: NEW_POLICY, projectIds: ["alpha"] },
            ]),
          }),
        })
      );
    });

    expect(getProjectRow("alpha").textContent).toContain("New Policy");
    expect(getProjectRow("alpha").textContent).not.toContain("Infinite");
  });

  it("updates the row and the default policy's count when a project leaves its policy", async () => {
    const environment = createMockEnvironment();
    await renderCard({ environment });
    expect(getProjectRow("beta").textContent).toContain("Weekly");
    expect(container.textContent).toContain("Applies to 1 project ");

    act(() => {
      commitMutation<RetentionPolicyProjectsPatchMutation>(environment, {
        mutation: RetentionPolicyProjectsPatchMutationNode,
        variables: {
          input: { id: WEEKLY_POLICY.id, removeProjects: ["beta"] },
        },
      });
    });
    await act(async () => {
      environment.mock.resolveMostRecentOperation((operation) =>
        MockPayloadGenerator.generate(operation, {
          Query: () => ({
            projectTraceRetentionPolicies: makePolicies([
              { policy: DEFAULT_POLICY, projectIds: ["alpha", "beta"] },
              { policy: WEEKLY_POLICY, projectIds: [] },
            ]),
          }),
        })
      );
    });

    expect(getProjectRow("beta").textContent).toContain(
      DEFAULT_RETENTION_POLICY_NAME
    );
    expect(getProjectRow("beta").textContent).toContain("Infinite");
    expect(container.textContent).toContain("Applies to 2 projects ");
  });

  it("counts the projects a policy holds beyond those it lists", async () => {
    const environment = createMockEnvironment();
    await renderCard({
      environment,
      policies: makePolicies([
        { policy: DEFAULT_POLICY, projectIds: ["alpha"] },
        {
          policy: WEEKLY_POLICY,
          projectIds: ["beta", "gamma", "delta", "epsilon", "zeta", "eta"],
          projectCount: 1200,
        },
      ]),
    });

    expect(container.textContent).toContain("and 1195 more");
  });
});
