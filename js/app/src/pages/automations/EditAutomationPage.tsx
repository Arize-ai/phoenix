import { useState } from "react";
import { graphql, useMutation } from "react-relay";
import { useLoaderData, useNavigate } from "react-router";
import invariant from "tiny-invariant";

import { Flex, PageHeader } from "@phoenix/components";
import { resolvePersistedAgentModel } from "@phoenix/components/agent/agentSessionModel";
import { useModelMenuData } from "@phoenix/components/generative/useModelMenuData";
import { useNotifySuccess } from "@phoenix/contexts";
import { useOwnedPreloadedQuery } from "@phoenix/hooks";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

import type { editAutomationLoaderQuery } from "./__generated__/editAutomationLoaderQuery.graphql";
import type { EditAutomationPageMutation } from "./__generated__/EditAutomationPageMutation.graphql";
import type { AutomationFormValues } from "./AutomationForm";
import { ALL_PROJECTS_ID, AutomationForm } from "./AutomationForm";
import { toAutomationInput } from "./automationFormValues";
import type { EditAutomationLoaderType } from "./editAutomationLoader";
import { editAutomationLoaderGql } from "./editAutomationLoader";
import { toSchedule } from "./scheduleUtils";
import { useAutomationProjectOptions } from "./useAutomationProjectOptions";

export function EditAutomationPage() {
  const queryRef = useLoaderData<EditAutomationLoaderType>();
  invariant(queryRef, "queryRef is required");
  const data = useOwnedPreloadedQuery<editAutomationLoaderQuery>({
    query: editAutomationLoaderGql,
    queryRef,
  });
  const { automation } = data;
  invariant(
    automation.__typename === "Automation",
    "The node is not an automation"
  );
  const projects = useAutomationProjectOptions(data);
  const { customProviders } = useModelMenuData();
  const navigate = useNavigate();
  const notifySuccess = useNotifySuccess();
  const [error, setError] = useState<string | null>(null);
  const [commit, isCommitting] = useMutation<EditAutomationPageMutation>(
    graphql`
      mutation EditAutomationPageMutation($input: PatchAutomationInput!) {
        patchAutomation(input: $input) {
          automation {
            id
            ...AutomationPage_automation
          }
        }
      }
    `
  );
  const automationPath = `/automations/${automation.id}`;
  const { agent } = automation;
  invariant(
    agent.model.__typename !== "%other",
    "The automation's model selection is not recognized"
  );
  const modelConfig = resolvePersistedAgentModel({
    model: agent.model,
    customProviders,
  });
  const defaultValues: AutomationFormValues = {
    name: automation.name,
    instructions: agent.instructions,
    projectId: automation.project?.id ?? ALL_PROJECTS_ID,
    schedule: toSchedule(automation.cronExpression),
    timeZone: automation.timeZone,
    model: {
      provider: modelConfig.provider,
      modelName: modelConfig.modelName ?? "",
      customProvider: modelConfig.customProvider ?? undefined,
    },
    effortLevel: agent.effortLevel ?? "DEFAULT",
    isReadOnly: agent.readOnly,
    startsNewChatEachRun: !automation.reuseSession,
    timeoutMinutes: Math.round(automation.timeoutSeconds / 60),
    webhookUrl: automation.webhookUrl ?? "",
  };

  const onSubmit = (values: AutomationFormValues) => {
    setError(null);
    commit({
      variables: { input: { id: automation.id, ...toAutomationInput(values) } },
      onCompleted: () => {
        notifySuccess({
          title: "Automation saved",
          message: `"${values.name.trim()}" uses the new settings on its next run.`,
        });
        navigate(automationPath);
      },
      onError: (mutationError) => {
        setError(getMutationErrorMessage(mutationError));
      },
    });
  };

  return (
    <Flex direction="column" height="100%" css={{ overflow: "hidden" }}>
      <PageHeader title={`Edit ${automation.name}`} />
      <div css={{ flex: "1 1 auto", overflowY: "auto" }}>
        <AutomationForm
          mode="edit"
          defaultValues={defaultValues}
          projects={projects}
          isSubmitting={isCommitting}
          error={error}
          cancelTo={automationPath}
          onSubmit={onSubmit}
        />
      </div>
    </Flex>
  );
}
