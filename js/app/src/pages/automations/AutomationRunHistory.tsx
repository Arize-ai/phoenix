import { css } from "@emotion/react";
import { graphql, useFragment } from "react-relay";

import {
  Alert,
  Button,
  Flex,
  Icon,
  Icons,
  LinkButton,
  StatusIndicator,
  Text,
  View,
} from "@phoenix/components";
import { useAssistantAgentEnabled } from "@phoenix/components/agent/useAssistantAgentEnabled";
import { useOpenAgentSession } from "@phoenix/components/agent/useOpenAgentSession";
import { MarkdownBlock } from "@phoenix/components/markdown";
import { useTimeFormatters } from "@phoenix/hooks";

import type { AutomationRunHistory_run$key } from "./__generated__/AutomationRunHistory_run.graphql";
import { formatRelativeTime, formatRunDuration } from "./automationRunFormat";
import { AutomationRunStatusIndicator } from "./AutomationRunStatusIndicator";

const runFragment = graphql`
  fragment AutomationRunHistory_run on AutomationRun {
    id
    status
    triggeredBy
    startedAt
    finishedAt
    summary
    error
    traceId
    agentSessionId
  }
`;

const runListItemCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-50);
  width: 100%;
  box-sizing: border-box;
  padding: var(--global-dimension-size-150) var(--global-dimension-size-200);
  border: none;
  border-bottom: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  border-left: var(--global-border-size-thick) solid transparent;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  &:hover {
    background-color: var(--global-color-gray-75);
  }
  &[data-selected="true"] {
    background-color: var(--global-color-gray-75);
    border-left-color: var(--global-color-primary);
  }
  &:focus-visible {
    outline: var(--global-border-size-thick) solid var(--global-color-primary);
    outline-offset: calc(-1 * var(--global-border-size-thick));
  }
`;

function getTriggerLabel(triggeredBy: "MANUAL" | "SCHEDULE") {
  return triggeredBy === "SCHEDULE" ? "Scheduled" : "Run by hand";
}

/** One row of the run history; selecting it shows the run's report. */
export function AutomationRunListItem({
  run,
  isSelected,
  onSelect,
}: {
  run: AutomationRunHistory_run$key;
  isSelected: boolean;
  onSelect: (runId: string) => void;
}) {
  const data = useFragment(runFragment, run);
  const { shortDateTimeFormatter } = useTimeFormatters();
  return (
    <button
      type="button"
      css={runListItemCSS}
      data-selected={isSelected}
      aria-current={isSelected}
      data-testid="automation-run-list-item"
      onClick={() => onSelect(data.id)}
    >
      <Flex direction="row" justifyContent="space-between" alignItems="center">
        <AutomationRunStatusIndicator status={data.status} />
        <Text size="XS" color="text-700">
          {formatRunDuration({
            startedAt: data.startedAt,
            finishedAt: data.finishedAt,
          })}
        </Text>
      </Flex>
      <Text size="XS" color="text-700">
        {shortDateTimeFormatter(new Date(data.startedAt))} ·{" "}
        {getTriggerLabel(data.triggeredBy)}
      </Text>
    </button>
  );
}

const reportCSS = css`
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  .automation-run-report__body {
    flex: 1 1 auto;
    overflow: auto;
    padding: var(--global-dimension-size-100) var(--global-dimension-size-200)
      var(--global-dimension-size-400);
  }
  .automation-run-report__working {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-100);
    padding: var(--global-dimension-size-300) var(--global-dimension-size-200);
    color: var(--global-text-color-700);
  }
`;

/** The report of one run: its outcome, the agent's summary and where to go next. */
export function AutomationRunReport({
  run,
}: {
  run: AutomationRunHistory_run$key;
}) {
  const data = useFragment(runFragment, run);
  const { fullTimeFormatter } = useTimeFormatters();
  const isAssistantEnabled = useAssistantAgentEnabled();
  const openAgentSession = useOpenAgentSession();
  const isRunning = data.status === "RUNNING";
  const agentSessionId = data.agentSessionId;
  return (
    <section css={reportCSS} aria-label="Run report">
      <View
        padding="size-200"
        borderBottomColor="default"
        borderBottomWidth="thin"
        flex="none"
      >
        <Flex
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          gap="size-200"
        >
          <Flex direction="column" gap="size-50" minWidth={0}>
            <AutomationRunStatusIndicator
              status={data.status}
              detail={formatRelativeTime(data.startedAt)}
            />
            <Text size="XS" color="text-700">
              {fullTimeFormatter(new Date(data.startedAt))} ·{" "}
              {getTriggerLabel(data.triggeredBy)} · Took{" "}
              {formatRunDuration({
                startedAt: data.startedAt,
                finishedAt: data.finishedAt,
              })}
            </Text>
          </Flex>
          <Flex direction="row" gap="size-100" flex="none">
            {data.traceId ? (
              <LinkButton
                size="S"
                to={`/redirects/traces/${data.traceId}`}
                leadingVisual={<Icon svg={<Icons.Trace />} />}
              >
                View trace
              </LinkButton>
            ) : null}
            {isAssistantEnabled && agentSessionId ? (
              <Button
                size="S"
                variant="primary"
                isDisabled={isRunning}
                leadingVisual={<Icon svg={<Icons.MessageCircle />} />}
                data-testid="automation-run-continue-in-chat-button"
                onPress={() => openAgentSession(agentSessionId)}
              >
                Continue in chat
              </Button>
            ) : null}
          </Flex>
        </Flex>
      </View>
      <div className="automation-run-report__body">
        {data.error ? (
          <View paddingTop="size-100">
            <Alert variant="danger" title="This run did not finish">
              {data.error}
            </Alert>
          </View>
        ) : null}
        {isRunning ? (
          <div className="automation-run-report__working">
            <StatusIndicator
              category="running"
              label="PXI is working"
              detail="The report appears here when the run finishes."
            />
          </div>
        ) : null}
        {data.summary ? (
          <MarkdownBlock mode="markdown" margin="none">
            {data.summary}
          </MarkdownBlock>
        ) : null}
      </div>
    </section>
  );
}
