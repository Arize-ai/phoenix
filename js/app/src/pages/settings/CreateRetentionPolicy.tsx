import { useState } from "react";
import { ConnectionHandler, graphql, useMutation } from "react-relay";

import { Alert, Text, View } from "@phoenix/components";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type {
  CreateRetentionPolicyMutation,
  ProjectTraceRetentionRuleInput,
} from "./__generated__/CreateRetentionPolicyMutation.graphql";
import type { RetentionPolicyFormParams } from "./RetentionPolicyForm";
import { RetentionPolicyForm } from "./RetentionPolicyForm";

export type RetentionPolicyProject = {
  id: string;
  name: string;
};

/**
 * A Wrapper around the RetentionPolicyForm component that is used to create a new retention policy.
 */
export function CreateRetentionPolicy(props: {
  onCreate: () => void;
  /** A project to apply the new policy to. */
  project?: RetentionPolicyProject;
}) {
  const [error, setError] = useState<string | null>(null);
  const notifySuccess = useNotifySuccess();
  const [submit, isSubmitting] = useMutation<CreateRetentionPolicyMutation>(
    graphql`
      mutation CreateRetentionPolicyMutation(
        $input: CreateProjectTraceRetentionPolicyInput!
        $connectionId: ID!
      ) {
        createProjectTraceRetentionPolicy(input: $input) {
          node
            @prependNode(
              connections: [$connectionId]
              edgeTypeName: "ProjectTraceRetentionPolicyEdge"
            ) {
            ...RetentionPoliciesTable_retentionPolicy
            projects(first: 1000) {
              edges {
                node {
                  id
                  ...UsageByProjectCard_projectRetentionPolicy
                }
              }
            }
          }
          query {
            projectTraceRetentionPolicies(first: 1000) {
              edges {
                node {
                  ...RetentionPoliciesTable_retentionPolicy
                }
              }
            }
          }
        }
      }
    `
  );

  const onSubmit = (params: RetentionPolicyFormParams) => {
    setError(null);
    let rule: ProjectTraceRetentionRuleInput;
    if (params.numberOfDays && params.numberOfTraces) {
      rule = {
        maxDaysOrCount: {
          maxDays: params.numberOfDays,
          maxCount: params.numberOfTraces,
        },
      };
    } else if (params.numberOfDays) {
      rule = {
        maxDays: {
          maxDays: params.numberOfDays,
        },
      };
    } else if (params.numberOfTraces) {
      rule = {
        maxCount: {
          maxCount: params.numberOfTraces,
        },
      };
    } else if (params.numberOfDays === 0) {
      rule = {
        maxDays: {
          maxDays: 0,
        },
      };
    } else {
      setError(
        "Invalid retention policy rule. Please enter a number of days or a number of traces, or both, to configure this policy."
      );
      return;
    }
    const connectionId = ConnectionHandler.getConnectionID(
      "client:root",
      "RetentionPoliciesTable_projectTraceRetentionPolicies"
    );
    submit({
      variables: {
        input: {
          cronExpression: params.schedule,
          rule,
          name: params.name,
          addProjects: props.project ? [props.project.id] : undefined,
        },
        connectionId,
      },
      onCompleted: () => {
        notifySuccess({
          title: "Retention policy created successfully",
          message: props.project
            ? `The retention policy has been created and applied to ${props.project.name}.`
            : "The retention policy has been created. You can now add this policy to projects.",
        });
        props.onCreate();
      },
      onError: (error) => {
        setError(
          getErrorMessagesFromRelayMutationError(error)?.join("\n") ??
            "An unknown error occurred while creating the retention policy. Please try again."
        );
      },
    });
  };
  return (
    <>
      {error && <Alert variant="danger">{error}</Alert>}
      {props.project && (
        <View paddingX="size-200" paddingTop="size-200">
          <Text>
            {"Applies to "}
            <Text weight="heavy">{props.project.name}</Text>
          </Text>
        </View>
      )}
      <RetentionPolicyForm
        onSubmit={onSubmit}
        isSubmitting={isSubmitting}
        mode="create"
      />
    </>
  );
}
