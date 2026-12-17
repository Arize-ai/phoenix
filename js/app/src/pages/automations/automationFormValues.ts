import type { ModelMenuValue } from "@phoenix/components/generative/ModelMenu";

import type {
  AutomationEffortLevel,
  AutomationFormValues,
} from "./AutomationForm";
import { ALL_PROJECTS_ID } from "./AutomationForm";
import type { AutomationTemplate } from "./automationTemplates";
import {
  DEFAULT_SCHEDULE,
  toCronExpression,
  toSchedule,
} from "./scheduleUtils";

const DEFAULT_TIMEOUT_MINUTES = 10;

/**
 * The values a new automation's form opens with. A template fills in the name,
 * instructions, schedule and read-only setting; everything else is a default.
 */
export function getNewAutomationFormValues({
  template,
  projectId,
  model,
  timeZone,
}: {
  template: AutomationTemplate | null;
  /** The project to scope to, or null for all projects. */
  projectId: string | null;
  model: ModelMenuValue;
  timeZone: string;
}): AutomationFormValues {
  return {
    name: template?.name ?? "",
    instructions: template?.instructions ?? "",
    projectId: projectId ?? ALL_PROJECTS_ID,
    schedule: template ? toSchedule(template.cronExpression) : DEFAULT_SCHEDULE,
    timeZone,
    model,
    effortLevel: "DEFAULT",
    isReadOnly: template?.isReadOnly ?? true,
    startsNewChatEachRun: true,
    timeoutMinutes: DEFAULT_TIMEOUT_MINUTES,
    webhookUrl: "",
  };
}

/**
 * The fields the create and patch mutations share, built from the form. Empty
 * optional values become null, which the patch mutation reads as "clear".
 */
export function toAutomationInput(values: AutomationFormValues) {
  const webhookUrl = values.webhookUrl.trim();
  return {
    name: values.name.trim(),
    instructions: values.instructions,
    model: values.model.customProvider
      ? {
          custom: {
            providerId: values.model.customProvider.id,
            modelName: values.model.modelName,
          },
        }
      : {
          builtin: {
            provider: values.model.provider,
            modelName: values.model.modelName,
          },
        },
    cronExpression: toCronExpression(values.schedule),
    timeZone: values.timeZone,
    effortLevel: toEffortLevelInput(values.effortLevel),
    readOnly: values.isReadOnly,
    projectId: values.projectId === ALL_PROJECTS_ID ? null : values.projectId,
    reuseSession: !values.startsNewChatEachRun,
    webhookUrl: webhookUrl === "" ? null : webhookUrl,
    timeoutSeconds: values.timeoutMinutes * 60,
  };
}

function toEffortLevelInput(
  effortLevel: AutomationEffortLevel
): "LOW" | "MEDIUM" | "HIGH" | null {
  return effortLevel === "DEFAULT" ? null : effortLevel;
}
