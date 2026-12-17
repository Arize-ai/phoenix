import { css } from "@emotion/react";
import { Suspense, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";

import {
  Alert,
  Button,
  ComboBox,
  ComboBoxItem,
  FieldError,
  Flex,
  Form,
  Heading,
  Input,
  Label,
  LinkButton,
  ListBox,
  ListBoxItem,
  Popover,
  Select,
  SelectChevronUpDownIcon,
  SelectValue,
  Skeleton,
  Switch,
  Text,
  TextArea,
  TextField,
} from "@phoenix/components";
import { AgentModelPicker } from "@phoenix/components/agent/AgentModelPicker";
import type { ModelMenuValue } from "@phoenix/components/generative/ModelMenu";
import { useTimeFormatters } from "@phoenix/hooks";

import { AutomationTemplateCards } from "./AutomationTemplateCards";
import type { Schedule, ScheduleFrequency } from "./scheduleUtils";
import {
  DAYS_OF_WEEK,
  describeCronExpression,
  formatTimeZoneCity,
  getCronExpressionError,
  getNextRunDate,
  toCronExpression,
  toSchedule,
} from "./scheduleUtils";

/** The project choice that scopes an automation to every project. */
export const ALL_PROJECTS_ID = "ALL_PROJECTS";

export type AutomationEffortLevel = "DEFAULT" | "LOW" | "MEDIUM" | "HIGH";

export type AutomationFormValues = {
  name: string;
  instructions: string;
  /** A project node ID, or {@link ALL_PROJECTS_ID}. */
  projectId: string;
  schedule: Schedule;
  timeZone: string;
  model: ModelMenuValue;
  effortLevel: AutomationEffortLevel;
  isReadOnly: boolean;
  /** The inverse of the server's `reuseSession`. */
  startsNewChatEachRun: boolean;
  timeoutMinutes: number;
  webhookUrl: string;
};

const FREQUENCY_LABELS: Record<ScheduleFrequency, string> = {
  HOURLY: "Every hour",
  DAILY: "Every day",
  WEEKDAYS: "Every weekday",
  WEEKLY: "Every week",
  CUSTOM: "Custom (cron)",
};
const FREQUENCIES = Object.keys(FREQUENCY_LABELS) as ScheduleFrequency[];

const EFFORT_LEVEL_LABELS: Record<AutomationEffortLevel, string> = {
  DEFAULT: "Model default",
  LOW: "Low",
  MEDIUM: "Medium",
  HIGH: "High",
};
const EFFORT_LEVELS = Object.keys(
  EFFORT_LEVEL_LABELS
) as AutomationEffortLevel[];

const TIMEOUT_MINUTE_OPTIONS = [5, 10, 30, 60];

const TIME_ZONES = Intl.supportedValuesOf("timeZone");

const formCSS = css`
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: var(--global-dimension-size-400);
  max-width: 1180px;
  margin: 0 auto;
  padding: var(--global-dimension-size-300) var(--global-dimension-size-300)
    var(--global-dimension-size-600);
  .automation-form__column {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-300);
    min-width: 0;
  }
  .automation-form__section {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-150);
  }
  .automation-form__panel {
    display: flex;
    flex-direction: column;
    gap: var(--global-dimension-size-200);
    padding: var(--global-dimension-size-200);
    border: var(--global-border-size-thin) solid
      var(--global-border-color-default);
    border-radius: var(--global-rounding-medium);
    background-color: var(--global-background-color-default);
  }
  .automation-form__schedule-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: var(--global-dimension-size-150);
    align-items: start;
  }
  .automation-form__instructions textarea {
    min-height: 260px;
    font-family: var(--global-font-family-mono, monospace);
    font-size: var(--global-font-size-s);
    line-height: 1.5;
  }
  .automation-form__variable {
    font-family: var(--global-font-family-mono, monospace);
    padding: 0 var(--global-dimension-size-50);
    border-radius: var(--global-rounding-small);
    background-color: var(--global-color-gray-100);
  }
`;

export function AutomationForm({
  mode,
  defaultValues,
  projects,
  initialTemplateId = null,
  isSubmitting,
  error,
  cancelTo,
  onSubmit,
}: {
  mode: "create" | "edit";
  defaultValues: AutomationFormValues;
  projects: ReadonlyArray<{ id: string; name: string }>;
  /** The template the default values came from, highlighted in the gallery. */
  initialTemplateId?: string | null;
  isSubmitting: boolean;
  /** Why the last save failed, shown above the footer. */
  error: string | null;
  /** Where Cancel leads. */
  cancelTo: string;
  onSubmit: (values: AutomationFormValues) => void;
}) {
  const { control, handleSubmit, setValue } = useForm<AutomationFormValues>({
    defaultValues,
    mode: "onBlur",
  });
  const [selectedTemplateId, setSelectedTemplateId] =
    useState(initialTemplateId);
  const schedule = useWatch({ control, name: "schedule" });
  const timeZone = useWatch({ control, name: "timeZone" });
  const isReadOnly = useWatch({ control, name: "isReadOnly" });
  const { fullTimeFormatter } = useTimeFormatters();
  const cronExpression = toCronExpression(schedule);
  const nextRunDate = getNextRunDate({ cronExpression, timeZone });

  return (
    <Form onSubmit={handleSubmit(onSubmit)}>
      <div css={formCSS}>
        <div className="automation-form__column">
          {mode === "create" ? (
            <section className="automation-form__section">
              <Heading level={2} weight="heavy">
                Start from a template
              </Heading>
              <AutomationTemplateCards
                selectedTemplateId={selectedTemplateId}
                onTemplateSelect={(template) => {
                  setSelectedTemplateId(template.id);
                  setValue("name", template.name, { shouldDirty: true });
                  setValue("instructions", template.instructions, {
                    shouldDirty: true,
                  });
                  setValue("schedule", toSchedule(template.cronExpression), {
                    shouldDirty: true,
                  });
                  setValue("isReadOnly", template.isReadOnly, {
                    shouldDirty: true,
                  });
                }}
              />
            </section>
          ) : null}
          <section className="automation-form__section">
            <Controller
              control={control}
              name="name"
              rules={{ required: "Give the automation a name" }}
              render={({ field, fieldState }) => (
                <TextField {...field} isInvalid={fieldState.invalid}>
                  <Label>Name</Label>
                  <Input
                    placeholder="Daily error triage"
                    data-testid="automation-form-name-input"
                  />
                  {fieldState.error ? (
                    <FieldError>{fieldState.error.message}</FieldError>
                  ) : null}
                </TextField>
              )}
            />
            <Controller
              control={control}
              name="instructions"
              rules={{ required: "Tell the assistant what to do on each run" }}
              render={({ field, fieldState }) => (
                <TextField
                  {...field}
                  isInvalid={fieldState.invalid}
                  className="automation-form__instructions"
                >
                  <Label>Instructions</Label>
                  <TextArea
                    placeholder="What should PXI look into on every run, and what should the report contain?"
                    data-testid="automation-form-instructions-input"
                  />
                  {fieldState.error ? (
                    <FieldError>{fieldState.error.message}</FieldError>
                  ) : (
                    <Text slot="description">
                      Filled in on every run:{" "}
                      <span className="automation-form__variable">{`{{project_name}}`}</span>{" "}
                      <span className="automation-form__variable">{`{{last_run_at}}`}</span>{" "}
                      <span className="automation-form__variable">{`{{now}}`}</span>
                    </Text>
                  )}
                </TextField>
              )}
            />
          </section>
          <section className="automation-form__section">
            <Heading level={2} weight="heavy">
              Schedule
            </Heading>
            <div className="automation-form__schedule-row">
              <Controller
                control={control}
                name="schedule"
                rules={{
                  validate: (value) =>
                    getCronExpressionError(toCronExpression(value)) ??
                    undefined,
                }}
                render={({ field, fieldState }) => (
                  <>
                    <Select
                      selectedKey={field.value.frequency}
                      onSelectionChange={(key) => {
                        field.onChange({
                          ...field.value,
                          frequency: key as ScheduleFrequency,
                          cronExpression: toCronExpression(field.value),
                        });
                      }}
                      data-testid="automation-form-frequency-select"
                    >
                      <Label>Repeats</Label>
                      <Button>
                        <SelectValue />
                        <SelectChevronUpDownIcon />
                      </Button>
                      <Popover>
                        <ListBox>
                          {FREQUENCIES.map((frequency) => (
                            <ListBoxItem
                              key={frequency}
                              id={frequency}
                              textValue={FREQUENCY_LABELS[frequency]}
                            >
                              {FREQUENCY_LABELS[frequency]}
                            </ListBoxItem>
                          ))}
                        </ListBox>
                      </Popover>
                    </Select>
                    {field.value.frequency === "WEEKLY" ? (
                      <Select
                        selectedKey={String(field.value.dayOfWeek)}
                        onSelectionChange={(key) => {
                          field.onChange({
                            ...field.value,
                            dayOfWeek: Number(key),
                          });
                        }}
                      >
                        <Label>On</Label>
                        <Button>
                          <SelectValue />
                          <SelectChevronUpDownIcon />
                        </Button>
                        <Popover>
                          <ListBox>
                            {DAYS_OF_WEEK.map((dayName, dayOfWeek) => (
                              <ListBoxItem
                                key={dayName}
                                id={String(dayOfWeek)}
                                textValue={dayName}
                              >
                                {dayName}
                              </ListBoxItem>
                            ))}
                          </ListBox>
                        </Popover>
                      </Select>
                    ) : null}
                    {field.value.frequency === "DAILY" ||
                    field.value.frequency === "WEEKDAYS" ||
                    field.value.frequency === "WEEKLY" ? (
                      <TextField
                        value={field.value.time}
                        onChange={(time) =>
                          field.onChange({ ...field.value, time })
                        }
                        onBlur={field.onBlur}
                      >
                        <Label>At</Label>
                        <Input type="time" />
                      </TextField>
                    ) : null}
                    {field.value.frequency === "CUSTOM" ? (
                      <TextField
                        value={field.value.cronExpression}
                        onChange={(nextCronExpression) =>
                          field.onChange({
                            ...field.value,
                            cronExpression: nextCronExpression,
                          })
                        }
                        onBlur={field.onBlur}
                        isInvalid={fieldState.invalid}
                      >
                        <Label>Cron expression</Label>
                        <Input placeholder="0 9 * * 1-5" />
                        {fieldState.error ? (
                          <FieldError>{fieldState.error.message}</FieldError>
                        ) : null}
                      </TextField>
                    ) : null}
                  </>
                )}
              />
              <Controller
                control={control}
                name="timeZone"
                render={({ field }) => (
                  <ComboBox
                    label="Time zone"
                    size="L"
                    selectedKey={field.value}
                    onSelectionChange={(key) => {
                      if (typeof key === "string") {
                        field.onChange(key);
                      }
                    }}
                    onBlur={field.onBlur}
                    menuTrigger="focus"
                  >
                    {TIME_ZONES.map((timeZoneName) => (
                      <ComboBoxItem
                        key={timeZoneName}
                        id={timeZoneName}
                        textValue={timeZoneName}
                      >
                        {timeZoneName}
                      </ComboBoxItem>
                    ))}
                  </ComboBox>
                )}
              />
            </div>
            {nextRunDate ? (
              <Text color="text-700" size="S">
                {describeCronExpression(cronExpression)},{" "}
                {formatTimeZoneCity(timeZone)} time. Next run:{" "}
                {fullTimeFormatter(nextRunDate)}.
              </Text>
            ) : null}
          </section>
          {error ? <Alert variant="danger">{error}</Alert> : null}
          <Flex direction="row" gap="size-100" justifyContent="end">
            <LinkButton to={cancelTo} size="M">
              Cancel
            </LinkButton>
            <Button
              type="submit"
              variant="primary"
              size="M"
              isDisabled={isSubmitting}
              data-testid="automation-form-submit-button"
            >
              {mode === "create"
                ? isSubmitting
                  ? "Creating..."
                  : "Create automation"
                : isSubmitting
                  ? "Saving..."
                  : "Save changes"}
            </Button>
          </Flex>
        </div>
        <div className="automation-form__column">
          <section className="automation-form__panel">
            <Heading level={3} weight="heavy">
              Scope
            </Heading>
            <Controller
              control={control}
              name="projectId"
              render={({ field }) => (
                <ComboBox
                  label="Project"
                  size="L"
                  selectedKey={field.value}
                  onSelectionChange={(key) => {
                    if (typeof key === "string") {
                      field.onChange(key);
                    }
                  }}
                  onBlur={field.onBlur}
                  menuTrigger="focus"
                  description="What the assistant is asked to look at."
                >
                  <ComboBoxItem id={ALL_PROJECTS_ID} textValue="All projects">
                    All projects
                  </ComboBoxItem>
                  {projects.map((project) => (
                    <ComboBoxItem
                      key={project.id}
                      id={project.id}
                      textValue={project.name}
                    >
                      {project.name}
                    </ComboBoxItem>
                  ))}
                </ComboBox>
              )}
            />
          </section>
          <section className="automation-form__panel">
            <Heading level={3} weight="heavy">
              Agent
            </Heading>
            <Flex direction="column" gap="size-50">
              <Text size="S" weight="heavy">
                Model
              </Text>
              <Controller
                control={control}
                name="model"
                render={({ field }) => (
                  <Suspense fallback={<Skeleton width="100%" height={32} />}>
                    <AgentModelPicker
                      value={field.value}
                      onChange={field.onChange}
                      placement="bottom start"
                      shouldFlip
                      triggerVariant="default"
                    />
                  </Suspense>
                )}
              />
            </Flex>
            <Controller
              control={control}
              name="effortLevel"
              render={({ field }) => (
                <Select
                  selectedKey={field.value}
                  onSelectionChange={(key) => field.onChange(key)}
                >
                  <Label>Reasoning effort</Label>
                  <Button>
                    <SelectValue />
                    <SelectChevronUpDownIcon />
                  </Button>
                  <Popover>
                    <ListBox>
                      {EFFORT_LEVELS.map((effortLevel) => (
                        <ListBoxItem
                          key={effortLevel}
                          id={effortLevel}
                          textValue={EFFORT_LEVEL_LABELS[effortLevel]}
                        >
                          {EFFORT_LEVEL_LABELS[effortLevel]}
                        </ListBoxItem>
                      ))}
                    </ListBox>
                  </Popover>
                </Select>
              )}
            />
            <Controller
              control={control}
              name="isReadOnly"
              render={({ field }) => (
                <Flex direction="column" gap="size-50">
                  <Switch
                    isSelected={field.value}
                    onChange={field.onChange}
                    data-testid="automation-form-read-only-switch"
                  >
                    <Label>Read-only</Label>
                  </Switch>
                  <Text size="XS" color="text-700">
                    {isReadOnly
                      ? "The assistant can read Phoenix data but cannot change anything."
                      : "The assistant can write, for example annotations. Nobody reviews a write before it applies."}
                  </Text>
                </Flex>
              )}
            />
          </section>
          <section className="automation-form__panel">
            <Heading level={3} weight="heavy">
              Runs
            </Heading>
            <Controller
              control={control}
              name="startsNewChatEachRun"
              render={({ field }) => (
                <Flex direction="column" gap="size-50">
                  <Switch isSelected={field.value} onChange={field.onChange}>
                    <Label>Start each run in a new chat</Label>
                  </Switch>
                  <Text size="XS" color="text-700">
                    {field.value
                      ? "Every run starts fresh and knows nothing about earlier runs."
                      : "Every run continues one chat, so the assistant remembers earlier runs."}
                  </Text>
                </Flex>
              )}
            />
            <Controller
              control={control}
              name="timeoutMinutes"
              render={({ field }) => (
                <Select
                  selectedKey={String(field.value)}
                  onSelectionChange={(key) => field.onChange(Number(key))}
                >
                  <Label>Time limit</Label>
                  <Button>
                    <SelectValue />
                    <SelectChevronUpDownIcon />
                  </Button>
                  <Popover>
                    <ListBox>
                      {TIMEOUT_MINUTE_OPTIONS.map((minutes) => (
                        <ListBoxItem
                          key={minutes}
                          id={String(minutes)}
                          textValue={`${minutes} minutes`}
                        >
                          {minutes} minutes
                        </ListBoxItem>
                      ))}
                    </ListBox>
                  </Popover>
                </Select>
              )}
            />
          </section>
          <section className="automation-form__panel">
            <Heading level={3} weight="heavy">
              Destinations
            </Heading>
            <Text size="S" color="text-700">
              Every run is kept in the automation&apos;s run history.
            </Text>
            <Controller
              control={control}
              name="webhookUrl"
              rules={{
                validate: (value) =>
                  value.trim() === "" ||
                  /^https?:\/\/\S+$/.test(value.trim()) ||
                  "Enter an http:// or https:// URL",
              }}
              render={({ field, fieldState }) => (
                <TextField {...field} isInvalid={fieldState.invalid}>
                  <Label>Webhook URL</Label>
                  <Input
                    placeholder="https://example.com/hooks/phoenix"
                    data-testid="automation-form-webhook-input"
                  />
                  {fieldState.error ? (
                    <FieldError>{fieldState.error.message}</FieldError>
                  ) : (
                    <Text slot="description">
                      Optional. Each finished run is posted here as JSON.
                    </Text>
                  )}
                </TextField>
              )}
            />
          </section>
        </div>
      </div>
    </Form>
  );
}
