import { describe, expect, it } from "vitest";

import type { AutomationFormValues } from "../AutomationForm";
import { ALL_PROJECTS_ID } from "../AutomationForm";
import {
  getNewAutomationFormValues,
  toAutomationInput,
} from "../automationFormValues";
import type { AutomationTemplate } from "../automationTemplates";
import { DEFAULT_SCHEDULE } from "../scheduleUtils";

const formValues: AutomationFormValues = {
  name: "  Morning error digest ",
  instructions: "Summarize the errors in {{project_name}}.",
  projectId: "UHJvamVjdDox",
  schedule: {
    frequency: "WEEKLY",
    time: "08:15",
    dayOfWeek: 3,
    cronExpression: "0 9 * * 1-5",
  },
  timeZone: "America/New_York",
  model: { provider: "OPENAI", modelName: "gpt-4o" },
  effortLevel: "HIGH",
  isReadOnly: false,
  startsNewChatEachRun: true,
  timeoutMinutes: 15,
  webhookUrl: "  https://hooks.example.com/run ",
};

describe("toAutomationInput", () => {
  it("builds the mutation input from the form values", () => {
    expect(toAutomationInput(formValues)).toEqual({
      name: "Morning error digest",
      instructions: "Summarize the errors in {{project_name}}.",
      model: { builtin: { provider: "OPENAI", modelName: "gpt-4o" } },
      cronExpression: "15 8 * * 3",
      timeZone: "America/New_York",
      effortLevel: "HIGH",
      readOnly: false,
      projectId: "UHJvamVjdDox",
      reuseSession: false,
      webhookUrl: "https://hooks.example.com/run",
      timeoutSeconds: 900,
    });
  });

  it("sends a null project for all projects", () => {
    expect(
      toAutomationInput({ ...formValues, projectId: ALL_PROJECTS_ID }).projectId
    ).toBeNull();
  });

  it.each(["", "   "])("sends a null webhook URL for %j", (webhookUrl) => {
    expect(
      toAutomationInput({ ...formValues, webhookUrl }).webhookUrl
    ).toBeNull();
  });

  it("sends a null effort level for the model's default effort", () => {
    expect(
      toAutomationInput({ ...formValues, effortLevel: "DEFAULT" }).effortLevel
    ).toBeNull();
  });

  it.each(["LOW", "MEDIUM", "HIGH"] as const)(
    "sends the %s effort level as chosen",
    (effortLevel) => {
      expect(
        toAutomationInput({ ...formValues, effortLevel }).effortLevel
      ).toBe(effortLevel);
    }
  );

  it.each([
    { startsNewChatEachRun: true, reuseSession: false },
    { startsNewChatEachRun: false, reuseSession: true },
  ])(
    "sends reuseSession $reuseSession when startsNewChatEachRun is $startsNewChatEachRun",
    ({ startsNewChatEachRun, reuseSession }) => {
      expect(
        toAutomationInput({ ...formValues, startsNewChatEachRun }).reuseSession
      ).toBe(reuseSession);
    }
  );

  it("selects a custom provider's model by the provider's ID", () => {
    expect(
      toAutomationInput({
        ...formValues,
        model: {
          provider: "OPENAI",
          modelName: "llama-3.3-70b",
          customProvider: {
            id: "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6Nw==",
            name: "Team gateway",
          },
        },
      }).model
    ).toEqual({
      custom: {
        providerId: "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6Nw==",
        modelName: "llama-3.3-70b",
      },
    });
  });

  it("sends a custom cron expression as written", () => {
    expect(
      toAutomationInput({
        ...formValues,
        schedule: {
          ...DEFAULT_SCHEDULE,
          frequency: "CUSTOM",
          cronExpression: "*/15 9-17 * * 1-5",
        },
      }).cronExpression
    ).toBe("*/15 9-17 * * 1-5");
  });
});

describe("getNewAutomationFormValues", () => {
  const template: AutomationTemplate = {
    id: "cost-watch",
    name: "Weekly cost watch",
    description: "Flag the traces that cost the most.",
    icon: "DollarSign",
    cadence: "Mondays at 8:00",
    cronExpression: "0 8 * * 1",
    isReadOnly: false,
    instructions: "List the ten most expensive traces in {{project_name}}.",
  };
  const model = { provider: "OPENAI", modelName: "gpt-4o" } as const;

  it("opens a blank form on the default schedule, scoped to all projects", () => {
    const newFormValues = getNewAutomationFormValues({
      template: null,
      projectId: null,
      model,
      timeZone: "Europe/Berlin",
    });

    expect(newFormValues).toMatchObject({
      name: "",
      instructions: "",
      projectId: ALL_PROJECTS_ID,
      schedule: DEFAULT_SCHEDULE,
      timeZone: "Europe/Berlin",
      isReadOnly: true,
    });
    expect(toAutomationInput(newFormValues)).toMatchObject({
      projectId: null,
      cronExpression: "0 9 * * 1-5",
      effortLevel: null,
      reuseSession: false,
      webhookUrl: null,
      timeoutSeconds: 600,
    });
  });

  it("fills the form from a template and scopes it to the given project", () => {
    const newFormValues = getNewAutomationFormValues({
      template,
      projectId: "UHJvamVjdDox",
      model,
      timeZone: "UTC",
    });

    expect(toAutomationInput(newFormValues)).toMatchObject({
      name: "Weekly cost watch",
      instructions: "List the ten most expensive traces in {{project_name}}.",
      projectId: "UHJvamVjdDox",
      cronExpression: "0 8 * * 1",
      readOnly: false,
    });
  });
});
