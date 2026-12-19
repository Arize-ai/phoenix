import { useMemo, useState } from "react";
import { graphql, readInlineData, useFragment } from "react-relay";

import {
  Card,
  Text,
  View,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import { DEFAULT_RETENTION_POLICY_NAME } from "@phoenix/constants";
import { useViewerCanManageRetentionPolicy } from "@phoenix/contexts/ViewerContext";
import { formatInt } from "@phoenix/utils/numberFormatUtils";
import { createPolicyRuleSummaryText } from "@phoenix/utils/retentionPolicyUtils";

import { NewRetentionPolicyDialog } from "../NewRetentionPolicyDialog";
import type { UsageByProjectCard_projectRetentionPolicy$key } from "./__generated__/UsageByProjectCard_projectRetentionPolicy.graphql";
import type { UsageByProjectCard_query$key } from "./__generated__/UsageByProjectCard_query.graphql";
import type { ProjectUsage, RankedProjectUsage } from "./projectUsage";
import { rankProjectsBySpans } from "./projectUsage";
import { ProjectUsageTable } from "./ProjectUsageTable";

const PROJECT_RETENTION_POLICY_FRAGMENT = graphql`
  fragment UsageByProjectCard_projectRetentionPolicy on Project @inline {
    traceRetentionPolicy {
      id
      name
      rule {
        __typename
        ... on TraceRetentionRuleMaxCount {
          maxCount
        }
        ... on TraceRetentionRuleMaxDays {
          maxDays
        }
        ... on TraceRetentionRuleMaxDaysOrCount {
          maxDays
          maxCount
        }
      }
    }
  }
`;

/**
 * Every project ranked by the spans it received in the time range, with its
 * retention policy and oldest trace.
 */
export function UsageByProjectCard({
  query,
  numDays,
}: {
  query: UsageByProjectCard_query$key;
  /** The number of days in the time range. */
  numDays: number;
}) {
  const canManageRetentionPolicy = useViewerCanManageRetentionPolicy();
  const [projectToAddPolicyTo, setProjectToAddPolicyTo] =
    useState<RankedProjectUsage | null>(null);
  const data = useFragment<UsageByProjectCard_query$key>(
    graphql`
      fragment UsageByProjectCard_query on Query
      @argumentDefinitions(timeRange: { type: "TimeRange!" }) {
        numProjects
        projects(
          first: 1000
          filter: { kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR] }
        ) {
          pageInfo {
            hasNextPage
          }
          edges {
            node {
              id
              name
              gradientStartColor
              gradientEndColor
              recordCount(timeRange: $timeRange)
              startTime
              ...UsageByProjectCard_projectRetentionPolicy
            }
          }
        }
      }
    `,
    query
  );
  const projects = useMemo(
    () =>
      rankProjectsBySpans(
        data.projects.edges.map(({ node }): ProjectUsage => {
          const { traceRetentionPolicy } =
            readInlineData<UsageByProjectCard_projectRetentionPolicy$key>(
              PROJECT_RETENTION_POLICY_FRAGMENT,
              node
            );
          const isOnDefaultPolicy =
            traceRetentionPolicy.name === DEFAULT_RETENTION_POLICY_NAME;
          const rule = traceRetentionPolicy.rule;
          const isRuleInfinite =
            rule.__typename === "TraceRetentionRuleMaxDays" &&
            rule.maxDays === 0;
          return {
            id: node.id,
            name: node.name,
            gradientStartColor: node.gradientStartColor,
            gradientEndColor: node.gradientEndColor,
            numSpans: node.recordCount,
            retentionPolicyName: traceRetentionPolicy.name,
            retentionRuleText: createPolicyRuleSummaryText(rule),
            isRetainedForever: isOnDefaultPolicy && isRuleInfinite,
            oldestTraceStartTime: node.startTime
              ? new Date(node.startTime)
              : null,
          };
        })
      ),
    [data.projects.edges]
  );
  return (
    <Card
      title="By project"
      subTitle={`Spans in the last ${numDays} days, most first`}
    >
      <ProjectUsageTable
        projects={projects}
        onAddPolicy={
          canManageRetentionPolicy ? setProjectToAddPolicyTo : undefined
        }
      />
      {data.projects.pageInfo.hasNextPage && (
        <View
          paddingX="size-200"
          paddingY="size-100"
          borderTopWidth="thin"
          borderColor="default"
        >
          <Text size="XS" color="text-700">
            {`Lists and ranks only the first ${formatInt(data.projects.edges.length)} of ${formatInt(data.numProjects)} projects.`}
          </Text>
        </View>
      )}
      <ViewportModalOverlay
        isOpen={projectToAddPolicyTo != null}
        onOpenChange={(isOpen) => {
          if (!isOpen) {
            setProjectToAddPolicyTo(null);
          }
        }}
      >
        <ViewportModal>
          {projectToAddPolicyTo && (
            <NewRetentionPolicyDialog
              project={{
                id: projectToAddPolicyTo.id,
                name: projectToAddPolicyTo.name,
              }}
            />
          )}
        </ViewportModal>
      </ViewportModalOverlay>
    </Card>
  );
}
