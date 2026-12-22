import { useMemo, useState } from "react";
import { graphql, readInlineData, useFragment, useMutation } from "react-relay";

import {
  Alert,
  Card,
  Modal,
  ModalOverlay,
  Text,
  View,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import { useViewerCanManageRetentionPolicy } from "@phoenix/contexts/ViewerContext";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";
import { formatInt } from "@phoenix/utils/numberFormatUtils";
import type { RetentionPolicyRule } from "@phoenix/utils/retentionPolicyUtils";
import {
  canRetentionRuleDeleteTraces,
  createPolicyRuleSummaryText,
} from "@phoenix/utils/retentionPolicyUtils";

import { NewRetentionPolicyDialog } from "../NewRetentionPolicyDialog";
import type { UsageByProjectCard_projectRetentionPolicy$key } from "./__generated__/UsageByProjectCard_projectRetentionPolicy.graphql";
import type { UsageByProjectCard_query$key } from "./__generated__/UsageByProjectCard_query.graphql";
import type { UsageByProjectCardAssignPolicyMutation } from "./__generated__/UsageByProjectCardAssignPolicyMutation.graphql";
import { AssignRetentionPolicyDialog } from "./AssignRetentionPolicyDialog";
import type { ProjectUsage, RankedProjectUsage } from "./projectUsage";
import { isProjectRetainedForever, rankProjectsBySpans } from "./projectUsage";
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

type RetentionPolicy = {
  id: string;
  name: string;
  rule: RetentionPolicyRule;
};

type PolicyAssignment = {
  project: RankedProjectUsage;
  policy: RetentionPolicy;
};

/**
 * Every project ranked by the spans it ingested in the time range, with its
 * retention policy and oldest trace. A viewer who manages retention policies
 * can assign a policy to a project from its row.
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
  const [assignPolicyError, setAssignPolicyError] = useState<string | null>(
    null
  );
  const [projectToAddPolicyTo, setProjectToAddPolicyTo] =
    useState<RankedProjectUsage | null>(null);
  const [assignmentToConfirm, setAssignmentToConfirm] =
    useState<PolicyAssignment | null>(null);
  const data = useFragment<UsageByProjectCard_query$key>(
    graphql`
      fragment UsageByProjectCard_query on Query
      @argumentDefinitions(timeRange: { type: "TimeRange!" }) {
        numProjects
        projects(
          first: 1000
          sort: { col: endTime, dir: desc }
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
        projectTraceRetentionPolicies(first: 1000) {
          edges {
            node {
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
        }
      }
    `,
    query
  );
  const [commitAssignPolicy] =
    useMutation<UsageByProjectCardAssignPolicyMutation>(graphql`
      mutation UsageByProjectCardAssignPolicyMutation(
        $input: PatchProjectTraceRetentionPolicyInput!
      ) {
        patchProjectTraceRetentionPolicy(input: $input) {
          query {
            ...RetentionPoliciesTable_policies
          }
        }
      }
    `);
  const projects = useMemo(
    () =>
      rankProjectsBySpans(
        data.projects.edges.map(({ node }): ProjectUsage => {
          const { traceRetentionPolicy } =
            readInlineData<UsageByProjectCard_projectRetentionPolicy$key>(
              PROJECT_RETENTION_POLICY_FRAGMENT,
              node
            );
          return {
            id: node.id,
            name: node.name,
            gradientStartColor: node.gradientStartColor,
            gradientEndColor: node.gradientEndColor,
            numSpans: node.recordCount,
            retentionPolicyId: traceRetentionPolicy.id,
            retentionPolicyName: traceRetentionPolicy.name,
            retentionRuleText: createPolicyRuleSummaryText(
              traceRetentionPolicy.rule
            ),
            isRetainedForever: isProjectRetainedForever({
              policyName: traceRetentionPolicy.name,
              rule: traceRetentionPolicy.rule,
            }),
            oldestTraceStartTime: node.startTime
              ? new Date(node.startTime)
              : null,
          };
        })
      ),
    [data.projects.edges]
  );
  const policies: RetentionPolicy[] =
    data.projectTraceRetentionPolicies.edges.map(({ node }) => node);

  const assignPolicy = ({ project, policy }: PolicyAssignment) => {
    setAssignPolicyError(null);
    commitAssignPolicy({
      variables: { input: { id: policy.id, addProjects: [project.id] } },
      onError: (error) => {
        setAssignPolicyError(
          getErrorMessagesFromRelayMutationError(error)?.join("\n") ??
            `An unknown error occurred while assigning ${policy.name} to ${project.name}.`
        );
      },
    });
  };

  const onAssignPolicy = ({
    project,
    policyId,
  }: {
    project: RankedProjectUsage;
    policyId: string;
  }) => {
    const policy = policies.find((policy) => policy.id === policyId);
    if (policy == null) {
      return;
    }
    const canDeleteTraces = canRetentionRuleDeleteTraces({
      rule: policy.rule,
      oldestTraceStartTime: project.oldestTraceStartTime,
    });
    if (canDeleteTraces) {
      setAssignmentToConfirm({ project, policy });
    } else {
      assignPolicy({ project, policy });
    }
  };

  return (
    <Card
      title="Projects"
      subTitle={`Spans in the last ${numDays} days, most first`}
    >
      {assignPolicyError && (
        <Alert
          variant="danger"
          banner
          title="Failed to assign policy"
          dismissable
          onDismissClick={() => setAssignPolicyError(null)}
        >
          {assignPolicyError}
        </Alert>
      )}
      <ProjectUsageTable
        projects={projects}
        retentionPolicyActions={
          canManageRetentionPolicy
            ? {
                policies: policies.map((policy) => ({
                  id: policy.id,
                  name: policy.name,
                  ruleText: createPolicyRuleSummaryText(policy.rule),
                })),
                onAssignPolicy,
                onNewPolicy: setProjectToAddPolicyTo,
              }
            : undefined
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
      <ModalOverlay
        isOpen={assignmentToConfirm != null}
        onOpenChange={(isOpen) => {
          if (!isOpen) {
            setAssignmentToConfirm(null);
          }
        }}
      >
        <Modal size="S">
          {assignmentToConfirm?.project.oldestTraceStartTime && (
            <AssignRetentionPolicyDialog
              projectName={assignmentToConfirm.project.name}
              policyName={assignmentToConfirm.policy.name}
              policyRuleText={createPolicyRuleSummaryText(
                assignmentToConfirm.policy.rule
              )}
              oldestTraceStartTime={
                assignmentToConfirm.project.oldestTraceStartTime
              }
              onAssign={() => {
                assignPolicy(assignmentToConfirm);
                setAssignmentToConfirm(null);
              }}
            />
          )}
        </Modal>
      </ModalOverlay>
    </Card>
  );
}
