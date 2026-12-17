import { useState } from "react";
import { graphql, useMutation } from "react-relay";
import { useLoaderData, useNavigate, useSearchParams } from "react-router";
import invariant from "tiny-invariant";

import { Flex, PageHeader } from "@phoenix/components";
import { useNotifySuccess } from "@phoenix/contexts";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import { useOwnedPreloadedQuery } from "@phoenix/hooks";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

import type { newAutomationLoaderQuery } from "./__generated__/newAutomationLoaderQuery.graphql";
import type { NewAutomationPageMutation } from "./__generated__/NewAutomationPageMutation.graphql";
import type { AutomationFormValues } from "./AutomationForm";
import { AutomationForm } from "./AutomationForm";
import {
  getNewAutomationFormValues,
  toAutomationInput,
} from "./automationFormValues";
import { AUTOMATION_TEMPLATES } from "./automationTemplates";
import type { NewAutomationLoaderType } from "./newAutomationLoader";
import { newAutomationLoaderGql } from "./newAutomationLoader";
import { useAutomationProjectOptions } from "./useAutomationProjectOptions";

const TEMPLATE_SEARCH_PARAM = "template";
const PROJECT_SEARCH_PARAM = "projectId";

export function NewAutomationPage() {
  const queryRef = useLoaderData<NewAutomationLoaderType>();
  invariant(queryRef, "queryRef is required");
  const data = useOwnedPreloadedQuery<newAutomationLoaderQuery>({
    query: newAutomationLoaderGql,
    queryRef,
  });
  const projects = useAutomationProjectOptions(data);
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const notifySuccess = useNotifySuccess();
  const defaultModelConfig = useAgentContext(
    (state) => state.defaultModelConfig
  );
  const [error, setError] = useState<string | null>(null);
  const [commit, isCommitting] = useMutation<NewAutomationPageMutation>(
    graphql`
      mutation NewAutomationPageMutation($input: CreateAutomationInput!) {
        createAutomation(input: $input) {
          automation {
            id
            name
          }
        }
      }
    `
  );

  const templateId = searchParams.get(TEMPLATE_SEARCH_PARAM);
  const template =
    AUTOMATION_TEMPLATES.find((candidate) => candidate.id === templateId) ??
    null;
  const requestedProjectId = searchParams.get(PROJECT_SEARCH_PARAM);
  const defaultValues = getNewAutomationFormValues({
    template,
    projectId:
      projects.find((project) => project.id === requestedProjectId)?.id ?? null,
    model: {
      provider: defaultModelConfig.provider,
      modelName: defaultModelConfig.modelName ?? "",
      customProvider: defaultModelConfig.customProvider ?? undefined,
    },
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  });

  const onSubmit = (values: AutomationFormValues) => {
    setError(null);
    commit({
      variables: { input: toAutomationInput(values) },
      onCompleted: (response) => {
        const { automation } = response.createAutomation;
        notifySuccess({
          title: "Automation created",
          message: `"${automation.name}" runs on its schedule from now on.`,
        });
        navigate(`/automations/${automation.id}`);
      },
      onError: (mutationError) => {
        setError(getMutationErrorMessage(mutationError));
      },
    });
  };

  return (
    <Flex direction="column" height="100%" css={{ overflow: "hidden" }}>
      <PageHeader
        title="New automation"
        subTitle="Give PXI instructions and a schedule. It works on its own and files a report after every run."
      />
      <div css={{ flex: "1 1 auto", overflowY: "auto" }}>
        <AutomationForm
          mode="create"
          defaultValues={defaultValues}
          projects={projects}
          initialTemplateId={template?.id ?? null}
          isSubmitting={isCommitting}
          error={error}
          cancelTo="/automations"
          onSubmit={onSubmit}
        />
      </div>
    </Flex>
  );
}
