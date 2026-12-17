import { css } from "@emotion/react";
import { startTransition, Suspense } from "react";
import { graphql, usePaginationFragment } from "react-relay";
import { useLoaderData, useNavigate, useSearchParams } from "react-router";
import invariant from "tiny-invariant";

import {
  Button,
  Flex,
  Heading,
  Icon,
  Icons,
  LinkButton,
  Loading,
  PageHeader,
  Text,
  View,
} from "@phoenix/components";
import { Counter } from "@phoenix/components/core/counter";
import { useViewerCanModify } from "@phoenix/contexts";
import { useInterval, useOwnedPreloadedQuery } from "@phoenix/hooks";

import type { automationLoaderQuery } from "./__generated__/automationLoaderQuery.graphql";
import type { AutomationPage_automation$key } from "./__generated__/AutomationPage_automation.graphql";
import type { AutomationPageRunsQuery } from "./__generated__/AutomationPageRunsQuery.graphql";
import { AutomationActionMenu } from "./AutomationActionMenu";
import { AutomationEnabledSwitch } from "./AutomationEnabledSwitch";
import type { AutomationLoaderType } from "./automationLoader";
import { automationLoaderGql } from "./automationLoader";
import { formatRelativeTime } from "./automationRunFormat";
import {
  AutomationRunListItem,
  AutomationRunReport,
} from "./AutomationRunHistory";
import { RunAutomationButton } from "./RunAutomationButton";
import { describeCronExpression, formatTimeZoneCity } from "./scheduleUtils";

const RUNS_PAGE_SIZE = 30;
const RUNNING_POLL_INTERVAL_MS = 2_000;
const IDLE_POLL_INTERVAL_MS = 20_000;
const RUN_ID_SEARCH_PARAM = "runId";

const mainCSS = css`
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  .automation-page__body {
    flex: 1 1 auto;
    min-height: 0;
    display: grid;
    grid-template-columns: 340px minmax(0, 1fr);
  }
  .automation-page__runs {
    display: flex;
    flex-direction: column;
    min-height: 0;
    border-right: var(--global-border-size-thin) solid
      var(--global-border-color-default);
  }
  .automation-page__run-list {
    flex: 1 1 auto;
    overflow: auto;
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .automation-page__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: var(--global-dimension-size-150);
    height: 100%;
    padding: var(--global-dimension-size-400);
    text-align: center;
  }
`;

export function AutomationPage() {
  return (
    <Suspense fallback={<Loading />}>
      <AutomationPageContent />
    </Suspense>
  );
}

function AutomationPageContent() {
  const loaderData = useLoaderData<AutomationLoaderType>();
  invariant(loaderData, "loaderData is required");
  const data = useOwnedPreloadedQuery<automationLoaderQuery>({
    query: automationLoaderGql,
    queryRef: loaderData,
  });
  if (data.automation.__typename !== "Automation") {
    return (
      <View padding="size-400">
        <Text color="text-700">This automation does not exist.</Text>
      </View>
    );
  }
  return <AutomationDetails automation={data.automation} />;
}

function AutomationDetails({
  automation,
}: {
  automation: AutomationPage_automation$key;
}) {
  const navigate = useNavigate();
  const canModify = useViewerCanModify();
  const [searchParams, setSearchParams] = useSearchParams();
  const { data, refetch, hasNext, loadNext, isLoadingNext } =
    usePaginationFragment<
      AutomationPageRunsQuery,
      AutomationPage_automation$key
    >(
      graphql`
        fragment AutomationPage_automation on Automation
        @refetchable(queryName: "AutomationPageRunsQuery")
        @argumentDefinitions(
          after: { type: "String", defaultValue: null }
          first: { type: "Int", defaultValue: 30 }
        ) {
          id
          name
          cronExpression
          timeZone
          enabled
          nextRunAt
          agent {
            readOnly
          }
          project {
            name
          }
          runs(first: $first, after: $after)
            @connection(key: "AutomationPage_runs") {
            __id
            edges {
              node {
                id
                status
                ...AutomationRunHistory_run
              }
            }
          }
        }
      `,
      automation
    );
  const runs = data.runs.edges.map(({ node }) => node);
  const isRunning = runs.some((run) => run.status === "RUNNING");
  useInterval(
    () => {
      startTransition(() => {
        refetch(
          { first: Math.max(runs.length, RUNS_PAGE_SIZE) },
          { fetchPolicy: "store-and-network" }
        );
      });
    },
    isRunning ? RUNNING_POLL_INTERVAL_MS : IDLE_POLL_INTERVAL_MS
  );
  const selectedRunId = searchParams.get(RUN_ID_SEARCH_PARAM);
  const selectedRun =
    runs.find((run) => run.id === selectedRunId) ?? runs.at(0) ?? null;
  const selectRun = (runId: string) => {
    setSearchParams(
      (previous) => {
        previous.set(RUN_ID_SEARCH_PARAM, runId);
        return previous;
      },
      { replace: true }
    );
  };
  const scheduleSummary = [
    describeCronExpression(data.cronExpression),
    `${formatTimeZoneCity(data.timeZone)} time`,
    data.project ? data.project.name : "All projects",
    data.agent.readOnly ? "Read-only" : "Can write",
    data.enabled && data.nextRunAt
      ? `Next run ${formatRelativeTime(data.nextRunAt)}`
      : "Paused",
  ].join(" · ");

  return (
    <main css={mainCSS}>
      <View borderBottomColor="default" borderBottomWidth="thin" flex="none">
        <PageHeader
          title={data.name}
          subTitle={scheduleSummary}
          extra={
            canModify ? (
              <Flex direction="row" gap="size-150" alignItems="center">
                <Flex direction="row" gap="size-100" alignItems="center">
                  <Text size="S" color="text-700">
                    {data.enabled ? "Enabled" : "Disabled"}
                  </Text>
                  <AutomationEnabledSwitch
                    automationId={data.id}
                    automationName={data.name}
                    isEnabled={data.enabled}
                  />
                </Flex>
                <LinkButton
                  size="S"
                  to={`/automations/${data.id}/edit`}
                  leadingVisual={<Icon svg={<Icons.Edit />} />}
                >
                  Edit
                </LinkButton>
                <RunAutomationButton
                  automationId={data.id}
                  automationName={data.name}
                  isRunning={isRunning}
                  runsConnectionId={data.runs.__id}
                  variant="primary"
                  onRunStarted={selectRun}
                />
                <AutomationActionMenu
                  automationId={data.id}
                  automationName={data.name}
                  onAutomationDeleted={() => navigate("/automations")}
                />
              </Flex>
            ) : null
          }
        />
      </View>
      <div className="automation-page__body">
        <aside className="automation-page__runs" aria-label="Run history">
          <View
            paddingX="size-200"
            paddingY="size-150"
            borderBottomColor="default"
            borderBottomWidth="thin"
            flex="none"
          >
            <Flex direction="row" gap="size-100" alignItems="center">
              <Heading level={2} weight="heavy">
                Run history
              </Heading>
              <Counter variant="quiet" count={runs.length} />
            </Flex>
          </View>
          <ul className="automation-page__run-list">
            {runs.map((run) => (
              <li key={run.id}>
                <AutomationRunListItem
                  run={run}
                  isSelected={run.id === selectedRun?.id}
                  onSelect={selectRun}
                />
              </li>
            ))}
            {hasNext ? (
              <li>
                <View padding="size-150">
                  <Button
                    size="S"
                    isDisabled={isLoadingNext}
                    onPress={() => loadNext(RUNS_PAGE_SIZE)}
                  >
                    {isLoadingNext ? "Loading..." : "Load more"}
                  </Button>
                </View>
              </li>
            ) : null}
          </ul>
        </aside>
        {selectedRun ? (
          <AutomationRunReport key={selectedRun.id} run={selectedRun} />
        ) : (
          <div className="automation-page__empty">
            <Heading level={2}>No runs yet</Heading>
            <Text color="text-700">
              {data.enabled && data.nextRunAt
                ? `The first scheduled run starts ${formatRelativeTime(data.nextRunAt)}. Run it now to see a report without waiting.`
                : "This automation is paused. Run it now to see a report."}
            </Text>
          </div>
        )}
      </div>
    </main>
  );
}
