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

function makeProject({ id, policy }: { id: string; policy: MockPolicy }) {
  return {
    __typename: "Project",
    id,
    name: id,
    gradientStartColor: "#000000",
    gradientEndColor: "#ffffff",
    recordCount: 10,
    startTime: null,
    traceRetentionPolicy: {
      id: policy.id,
      name: policy.name,
      rule: policy.rule,
    },
  };
}

/** Policies with the projects each one holds, as the server lists them. */
function makePolicies(
  policies: { policy: MockPolicy; projectIds: string[] }[]
) {
  return {
    edges: policies.map(({ policy, projectIds }) => ({
      node: {
        __typename: "ProjectTraceRetentionPolicy",
        ...policy,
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
      }
    `,
    { timeRange: { start: "2026-11-01T00:00:00Z" } }
  );
  return (
    <>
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

async function renderCard(
  environment: MockEnvironment,
  {
    numProjects = 2,
    hasMoreProjects = false,
  }: { numProjects?: number; hasMoreProjects?: boolean } = {}
) {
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
          numProjects,
          projects: {
            pageInfo: { hasNextPage: hasMoreProjects },
            edges: [
              { node: makeProject({ id: "alpha", policy: DEFAULT_POLICY }) },
              { node: makeProject({ id: "beta", policy: WEEKLY_POLICY }) },
            ],
          },
          projectTraceRetentionPolicies: makePolicies([
            { policy: DEFAULT_POLICY, projectIds: ["alpha"] },
            { policy: WEEKLY_POLICY, projectIds: ["beta"] },
          ]),
        }),
      })
    );
  });
}

function getProjectRow(projectName: string): HTMLTableRowElement {
  const card = [...container.querySelectorAll("h3")]
    .find((heading) => heading.textContent === "By project")
    ?.closest("section");
  const row = [...(card?.querySelectorAll("tbody tr") ?? [])].find(
    (candidate) =>
      candidate.querySelector("td")?.textContent?.includes(projectName)
  );
  if (!(row instanceof HTMLTableRowElement)) {
    throw new Error(`Missing the By project row of ${projectName}`);
  }
  return row;
}

function queryAddPolicyButton(projectName: string) {
  return getProjectRow(projectName).querySelector<HTMLButtonElement>(
    `button[aria-label="Add a retention policy to ${projectName}"]`
  );
}

describe("UsageByProjectCard", () => {
  it("offers Add policy only to projects kept forever on the default policy", async () => {
    const environment = createMockEnvironment();
    await renderCard(environment);

    expect(queryAddPolicyButton("alpha")).not.toBeNull();
    expect(queryAddPolicyButton("beta")).toBeNull();
  });

  it("says when it lists only some of the projects", async () => {
    const environment = createMockEnvironment();
    await renderCard(environment, { numProjects: 1500, hasMoreProjects: true });

    expect(container.textContent).toContain(
      "Lists and ranks only the first 2 of 1,500 projects."
    );
  });

  it("offers no Add policy to a viewer who cannot manage retention policies", async () => {
    window.Config.authenticationEnabled = true;
    const environment = createMockEnvironment();
    await renderCard(environment);

    expect(queryAddPolicyButton("alpha")).toBeNull();
  });

  it("creates a policy applied to the project and updates its row", async () => {
    const environment = createMockEnvironment();
    const user = userEvent.setup();
    await renderCard(environment);

    const addPolicyButton = queryAddPolicyButton("alpha");
    if (!addPolicyButton) throw new Error("Missing Add policy for alpha");
    await act(() => user.click(addPolicyButton));
    const dialog = document.querySelector('[role="dialog"]');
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
    expect(queryAddPolicyButton("alpha")).toBeNull();
  });

  it("updates a row when a project leaves its policy for the default", async () => {
    const environment = createMockEnvironment();
    await renderCard(environment);
    expect(getProjectRow("beta").textContent).toContain("Weekly");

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
    expect(queryAddPolicyButton("beta")).not.toBeNull();
  });
});
