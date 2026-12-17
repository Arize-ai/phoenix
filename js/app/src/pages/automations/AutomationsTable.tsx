import { css } from "@emotion/react";
import { flexRender, useTable } from "@tanstack/react-table";
import { startTransition, useMemo } from "react";
import {
  ConnectionHandler,
  graphql,
  useRefetchableFragment,
} from "react-relay";
import { Link, useNavigate } from "react-router";

import { Flex, Heading, Icon, Icons, Text, View } from "@phoenix/components";
import { tableCSS } from "@phoenix/components/table/styles";
import type { ColumnDef } from "@phoenix/components/table/tableFeatures";
import { appTableFeatures } from "@phoenix/components/table/tableFeatures";
import { useViewerCanModify } from "@phoenix/contexts";
import { useInterval } from "@phoenix/hooks";

import type {
  AutomationsTable_automations$data,
  AutomationsTable_automations$key,
} from "./__generated__/AutomationsTable_automations.graphql";
import type { AutomationsTableRefetchQuery } from "./__generated__/AutomationsTableRefetchQuery.graphql";
import { AutomationActionMenu } from "./AutomationActionMenu";
import { AutomationEnabledSwitch } from "./AutomationEnabledSwitch";
import { formatRelativeTime, getRunHeadline } from "./automationRunFormat";
import { AutomationRunStatusIndicator } from "./AutomationRunStatusIndicator";
import { AutomationTemplateCards } from "./AutomationTemplateCards";
import { RunAutomationButton } from "./RunAutomationButton";
import { describeCronExpression, formatTimeZoneCity } from "./scheduleUtils";

export const AUTOMATIONS_CONNECTION_KEY = "AutomationsTable_automations";

const RUNNING_POLL_INTERVAL_MS = 2_000;
const IDLE_POLL_INTERVAL_MS = 30_000;

type AutomationRow =
  AutomationsTable_automations$data["automations"]["edges"][number]["node"];

const automationsTableCSS = css`
  tbody tr {
    cursor: pointer;
  }
  td {
    white-space: nowrap;
  }
  /* The last-run column takes the width the others leave and truncates. */
  td:nth-of-type(3) {
    width: 100%;
    max-width: 0;
  }
  .automations-table__headline {
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .automations-table__name {
    color: inherit;
    font-weight: 600;
    text-decoration: none;
    &:hover {
      text-decoration: underline;
    }
  }
`;

const emptyCSS = css`
  max-width: 1100px;
  margin: 0 auto;
  padding: var(--global-dimension-size-400) var(--global-dimension-size-200);
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-300);
`;

export function AutomationsTable({
  query,
}: {
  query: AutomationsTable_automations$key;
}) {
  const navigate = useNavigate();
  const canModify = useViewerCanModify();
  const [data, refetch] = useRefetchableFragment<
    AutomationsTableRefetchQuery,
    AutomationsTable_automations$key
  >(
    graphql`
      fragment AutomationsTable_automations on Query
      @refetchable(queryName: "AutomationsTableRefetchQuery")
      @argumentDefinitions(
        count: { type: "Int", defaultValue: 100 }
        cursor: { type: "String" }
      ) {
        automations(first: $count, after: $cursor)
          @connection(key: "AutomationsTable_automations") {
          edges {
            node {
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
                id
                name
              }
              lastRun {
                id
                status
                startedAt
                finishedAt
                summary
                error
              }
            }
          }
        }
      }
    `,
    query
  );
  const rows = useMemo(
    () => data.automations.edges.map(({ node }) => node),
    [data.automations.edges]
  );
  const connectionId = useMemo(
    () =>
      ConnectionHandler.getConnectionID(
        "client:root",
        AUTOMATIONS_CONNECTION_KEY
      ),
    []
  );
  const hasRunningAutomation = rows.some(
    (row) => row.lastRun?.status === "RUNNING"
  );
  useInterval(
    () => {
      startTransition(() => {
        refetch({}, { fetchPolicy: "store-and-network" });
      });
    },
    hasRunningAutomation ? RUNNING_POLL_INTERVAL_MS : IDLE_POLL_INTERVAL_MS
  );

  const columns = useMemo<ColumnDef<AutomationRow>[]>(
    () => [
      {
        header: "Name",
        accessorKey: "name",
        cell: ({ row }) => {
          const { id, name, project, agent } = row.original;
          return (
            <Flex direction="column" gap="size-25">
              <Link
                className="automations-table__name"
                to={`/automations/${id}`}
                onClick={(event) => event.stopPropagation()}
              >
                {name}
              </Link>
              <Text size="XS" color="text-700">
                {project ? project.name : "All projects"}
                {agent.readOnly ? " · Read-only" : " · Can write"}
              </Text>
            </Flex>
          );
        },
      },
      {
        header: "Schedule",
        accessorKey: "cronExpression",
        cell: ({ row }) => {
          const { cronExpression, timeZone, enabled, nextRunAt } = row.original;
          return (
            <Flex direction="column" gap="size-25">
              <Text>{describeCronExpression(cronExpression)}</Text>
              <Text size="XS" color="text-700">
                {enabled && nextRunAt
                  ? `Next run ${formatRelativeTime(nextRunAt)} · ${formatTimeZoneCity(timeZone)} time`
                  : "Paused"}
              </Text>
            </Flex>
          );
        },
      },
      {
        header: "Last run",
        id: "lastRun",
        cell: ({ row }) => {
          const { lastRun } = row.original;
          if (!lastRun) {
            return <Text color="text-700">Never run</Text>;
          }
          const headline =
            lastRun.status === "RUNNING"
              ? "The agent is working"
              : (getRunHeadline(lastRun.summary) ?? lastRun.error);
          return (
            <Flex direction="column" gap="size-25">
              <AutomationRunStatusIndicator
                status={lastRun.status}
                detail={formatRelativeTime(lastRun.startedAt)}
              />
              {headline ? (
                <Text size="XS" color="text-700">
                  <span
                    className="automations-table__headline"
                    title={headline}
                  >
                    {headline}
                  </span>
                </Text>
              ) : null}
            </Flex>
          );
        },
      },
      {
        header: "Enabled",
        accessorKey: "enabled",
        cell: ({ row }) => (
          <div onClick={(event) => event.stopPropagation()}>
            <AutomationEnabledSwitch
              automationId={row.original.id}
              automationName={row.original.name}
              isEnabled={row.original.enabled}
            />
          </div>
        ),
      },
      {
        id: "actions",
        cell: ({ row }) => (
          <Flex
            direction="row"
            gap="size-100"
            width="100%"
            justifyContent="end"
          >
            <div onClick={(event) => event.stopPropagation()}>
              <Flex direction="row" gap="size-100">
                <RunAutomationButton
                  automationId={row.original.id}
                  automationName={row.original.name}
                  isRunning={row.original.lastRun?.status === "RUNNING"}
                />
                <AutomationActionMenu
                  automationId={row.original.id}
                  automationName={row.original.name}
                  connectionIds={[connectionId]}
                />
              </Flex>
            </div>
          </Flex>
        ),
        meta: { textAlign: "right" },
      },
    ],
    [connectionId]
  );

  const visibleColumns = useMemo(
    () =>
      canModify
        ? columns
        : columns.filter(
            (column) => column.id !== "actions" && column.header !== "Enabled"
          ),
    [canModify, columns]
  );

  const table = useTable({
    features: appTableFeatures,
    columns: visibleColumns,
    data: rows,
  });

  if (rows.length === 0) {
    return (
      <div css={emptyCSS}>
        <Flex direction="column" gap="size-100" alignItems="center">
          <Icon
            svg={<Icons.Repeat />}
            css={css`
              font-size: var(--global-font-size-xxl);
              color: var(--global-color-primary);
            `}
          />
          <Heading level={2}>Put PXI on a schedule</Heading>
          <View maxWidth="640px">
            <Text color="text-700" css={css({ textAlign: "center" })}>
              An automation runs the Phoenix assistant unattended: it reads your
              traces, writes a report, and leaves a chat you can pick up where
              it stopped. Start from a template or write your own.
            </Text>
          </View>
        </Flex>
        {canModify ? <AutomationTemplateCards /> : null}
      </div>
    );
  }

  return (
    <table css={css(tableCSS, automationsTableCSS)}>
      <thead>
        {table.getHeaderGroups().map((headerGroup) => (
          <tr key={headerGroup.id}>
            {headerGroup.headers.map((header) => (
              <th colSpan={header.colSpan} key={header.id}>
                {header.isPlaceholder
                  ? null
                  : flexRender(
                      header.column.columnDef.header,
                      header.getContext()
                    )}
              </th>
            ))}
          </tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map((row) => (
          <tr
            key={row.id}
            data-testid="automation-row"
            onClick={() => navigate(`/automations/${row.original.id}`)}
          >
            {row.getVisibleCells().map((cell) => (
              <td key={cell.id}>
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
