import { css } from "@emotion/react";
import type { Ref } from "react";
import { useRef } from "react";

import {
  Button,
  Card,
  CardCollapsedPreview,
  FieldError,
  Flex,
  Icon,
  Icons,
  Input,
  Label,
  ListBox,
  Popover,
  Select,
  SelectChevronUpDownIcon,
  SelectItem,
  SelectValue,
  Text,
  TextField,
  View,
} from "@phoenix/components";
import { fieldBaseCSS } from "@phoenix/components/core/field/styles";
import {
  createChoiceOption,
  createDecisionQuestion,
  createScaleLevel,
  DECISION_QUESTION_TYPES,
  decisionFieldId,
  type DecisionQuestionErrors,
  MAX_CHOICE_OPTIONS,
  MAX_SCALE_LEVELS,
  MIN_CHOICE_OPTIONS,
  MIN_SCALE_LEVELS,
} from "@phoenix/components/playground/decisionUtils";
import { TemplateInput } from "@phoenix/components/templateEditor";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import type {
  DecisionQuestionDraft,
  DecisionQuestionType,
} from "@phoenix/store/playground/types";

const identityRowCSS = css`
  display: grid;
  grid-template-columns: minmax(8em, 12em) minmax(0, 1fr);
  gap: var(--global-dimension-size-100);
  align-items: start;
`;

const criteriaCSS = css`
  border-top: 1px solid var(--global-card-border-color);
`;

const optionRowCSS = css`
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr);
  gap: var(--global-dimension-size-100);
  align-items: start;
`;

const levelRowCSS = css`
  display: grid;
  grid-template-columns: 2ch minmax(6em, 0.8fr) minmax(0, 1.6fr);
  gap: var(--global-dimension-size-100);
  align-items: start;
`;

/** The last cell of a row: its field, then the row's buttons beside it. */
const trailingCellCSS = css`
  display: flex;
  gap: var(--global-dimension-size-100);
  align-items: start;
  min-width: 0;
  > :first-child {
    flex: 1 1 auto;
    min-width: 0;
  }
`;

const twoUpCSS = css`
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--global-dimension-size-100);
`;

const listCSS = css`
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
`;

type Props = {
  question: DecisionQuestionDraft;
  /**
   * The playground's template format. Instructions and criteria are
   * templates in it, as message content is; names, choice values and level
   * labels are identifiers and stay as written.
   */
  templateFormat: TemplateFormat;
  /** Dataset paths the templates can autocomplete. */
  availablePaths?: string[];
  index: number;
  errors: DecisionQuestionErrors | undefined;
  isDisabled: boolean;
  canRemove: boolean;
  /** Called with an id from {@link decisionFieldId} when the user leaves a field. */
  onTouch: (fieldId: string) => void;
  onChange: (patch: Partial<DecisionQuestionDraft>) => void;
  onRemove: () => void;
  /**
   * Bumped when the question is edited from outside the form (PXI), so the
   * template inputs, which only read their text on mount, remount.
   */
  externalRevision: number;
};

function isQuestionType(key: unknown): key is DecisionQuestionType {
  return key === "choice" || key === "predicate" || key === "scale";
}

/**
 * One question as a card: its type, name and instructions as labelled
 * fields, then the criteria for its type under a rule, so nobody hand-writes
 * the System One or OpenAI JSON for options or levels.
 */
export function DecisionQuestionEditor({
  question,
  templateFormat,
  availablePaths,
  index,
  errors,
  isDisabled,
  canRemove,
  onTouch,
  onChange,
  onRemove,
  externalRevision,
}: Props) {
  const label = question.name.trim() || `question ${index + 1}`;
  const typeLabel = DECISION_QUESTION_TYPES.find(
    ({ id }) => id === question.type
  )?.label;
  const nameError = errors?.name
    ? errors.name === "Required"
      ? "Give the question a name; it keys the answer."
      : "Another question already has this name."
    : undefined;
  return (
    <Card
      collapsible
      interactiveTitle
      collapseButtonLabel={`${label} question`}
      testId={`decision-question-${index}`}
      headerContent={
        <CardCollapsedPreview>{question.instructions}</CardCollapsedPreview>
      }
      title={
        <Flex direction="row" gap="size-100" alignItems="baseline">
          <Text>{question.name.trim() || `Question ${index + 1}`}</Text>
          <Text size="S" color="text-500">
            {typeLabel}
          </Text>
        </Flex>
      }
      extra={
        <Button
          size="S"
          aria-label={`Delete ${label}`}
          leadingVisual={<Icon svg={<Icons.Trash />} />}
          isDisabled={isDisabled || !canRemove}
          onPress={onRemove}
        />
      }
    >
      <View paddingX="size-200" paddingY="size-150">
        <Flex direction="column" gap="size-100">
          <div css={identityRowCSS}>
            <Select
              size="S"
              selectedKey={question.type}
              isDisabled={isDisabled}
              onSelectionChange={(key) => {
                if (!isQuestionType(key) || key === question.type) return;
                // Seed criteria for the new type so the card never opens on a
                // validation error.
                const seeded = createDecisionQuestion({ type: key });
                onChange({
                  type: key,
                  choices: question.choices.length
                    ? question.choices
                    : seeded.choices,
                  levels: question.levels.length
                    ? question.levels
                    : seeded.levels,
                });
              }}
            >
              <Label>Type</Label>
              <Button size="S">
                <SelectValue>{({ selectedText }) => selectedText}</SelectValue>
                <SelectChevronUpDownIcon />
              </Button>
              <Popover placement="bottom start" offset={4}>
                <ListBox>
                  {DECISION_QUESTION_TYPES.map((questionType) => (
                    <SelectItem
                      key={questionType.id}
                      id={questionType.id}
                      textValue={questionType.label}
                    >
                      <Flex direction="column">
                        <Text>{questionType.label}</Text>
                        <Text size="XS" color="text-700">
                          {questionType.description}
                        </Text>
                      </Flex>
                    </SelectItem>
                  ))}
                </ListBox>
              </Popover>
            </Select>
            <TextField
              size="S"
              value={question.name}
              onChange={(name) => onChange({ name })}
              onBlur={() => onTouch(decisionFieldId.name(question.id))}
              isDisabled={isDisabled}
              isInvalid={!!nameError}
            >
              <Label>Name</Label>
              <Input placeholder="e.g. relevant" />
              <FieldError>{nameError}</FieldError>
            </TextField>
          </div>
          <div css={fieldBaseCSS}>
            <Label>Instructions</Label>
            <TemplateInput
              key={`${question.id}-${externalRevision}`}
              isMultiLine
              aria-label={`Instructions for ${label}`}
              templateFormat={templateFormat}
              availablePaths={availablePaths}
              defaultValue={question.instructions}
              placeholder="What should the model decide about the state?"
              readOnly={isDisabled}
              isInvalid={!!errors?.instructions}
              errorMessage={
                errors?.instructions
                  ? "Say what the model should decide."
                  : undefined
              }
              onChange={(instructions) => onChange({ instructions })}
              onBlur={() => onTouch(decisionFieldId.instructions(question.id))}
            />
          </div>
        </Flex>
      </View>
      <div css={criteriaCSS}>
        <View key={externalRevision} paddingX="size-200" paddingY="size-150">
          {question.type === "choice" ? (
            <ChoiceCriteriaEditor
              question={question}
              templateFormat={templateFormat}
              errors={errors}
              isDisabled={isDisabled}
              onTouch={onTouch}
              onChange={onChange}
            />
          ) : question.type === "scale" ? (
            <ScaleCriteriaEditor
              question={question}
              templateFormat={templateFormat}
              errors={errors}
              isDisabled={isDisabled}
              onTouch={onTouch}
              onChange={onChange}
            />
          ) : (
            <PredicateCriteriaEditor
              question={question}
              templateFormat={templateFormat}
              isDisabled={isDisabled}
              onChange={onChange}
            />
          )}
        </View>
      </div>
    </Card>
  );
}

type CriteriaProps = Pick<
  Props,
  | "question"
  | "templateFormat"
  | "errors"
  | "isDisabled"
  | "onTouch"
  | "onChange"
>;

function AddRowButton({
  label,
  isDisabled,
  onPress,
  ref,
}: {
  label: string;
  isDisabled: boolean;
  onPress: () => void;
  ref: Ref<HTMLButtonElement>;
}) {
  return (
    <Flex direction="row" justifyContent="end">
      <Button
        ref={ref}
        size="S"
        variant="quiet"
        leadingVisual={<Icon svg={<Icons.Plus />} />}
        isDisabled={isDisabled}
        onPress={onPress}
      >
        {label}
      </Button>
    </Flex>
  );
}

function CriteriaLabel({ children }: { children: string }) {
  return (
    <Text size="XS" weight="heavy">
      {children}
    </Text>
  );
}

function ListError({ children }: { children: string | undefined }) {
  return children ? (
    <Text size="XS" color="danger" role="alert">
      {children}
    </Text>
  ) : null;
}

function ChoiceCriteriaEditor({
  question,
  templateFormat,
  errors,
  isDisabled,
  onTouch,
  onChange,
}: CriteriaProps) {
  const updateOption = (
    optionId: string,
    patch: { value?: string; description?: string }
  ) =>
    onChange({
      choices: question.choices.map((option) =>
        option.id === optionId ? { ...option, ...patch } : option
      ),
    });
  const canAddOption = question.choices.length < MAX_CHOICE_OPTIONS;
  // Removing an option removes the focused button; focus moves to "Add option".
  const addOptionButtonRef = useRef<HTMLButtonElement>(null);
  return (
    <Flex direction="column" gap="size-100">
      <div css={optionRowCSS}>
        <CriteriaLabel>Option</CriteriaLabel>
        <CriteriaLabel>Description</CriteriaLabel>
      </div>
      <ul css={listCSS} aria-label="Choice options">
        {question.choices.map((option, optionIndex) => {
          const optionError = errors?.choiceOptions?.[option.id];
          return (
            <li key={option.id} css={optionRowCSS}>
              <TextField
                size="S"
                aria-label={`Option ${optionIndex + 1} value`}
                value={option.value}
                onChange={(value) => updateOption(option.id, { value })}
                onBlur={() => onTouch(decisionFieldId.option(option.id))}
                isDisabled={isDisabled}
                isInvalid={!!optionError}
              >
                <Input placeholder="value" />
                {optionError ? <FieldError>{optionError}</FieldError> : null}
              </TextField>
              <div css={trailingCellCSS}>
                <TemplateInput
                  key={option.id}
                  aria-label={`Option ${optionIndex + 1} description`}
                  templateFormat={templateFormat}
                  defaultValue={option.description}
                  placeholder="when to pick this (optional)"
                  readOnly={isDisabled}
                  onChange={(description) =>
                    updateOption(option.id, { description })
                  }
                />
                {optionIndex >= MIN_CHOICE_OPTIONS ? (
                  <Button
                    size="S"
                    aria-label={`Remove option ${optionIndex + 1}`}
                    leadingVisual={<Icon svg={<Icons.Trash />} />}
                    isDisabled={isDisabled}
                    onPress={() => {
                      onChange({
                        choices: question.choices.filter(
                          (candidate) => candidate.id !== option.id
                        ),
                      });
                      addOptionButtonRef.current?.focus();
                    }}
                  />
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <ListError>{errors?.choices}</ListError>
      <AddRowButton
        ref={addOptionButtonRef}
        label="Add option"
        isDisabled={isDisabled || !canAddOption}
        onPress={() =>
          onChange({ choices: [...question.choices, createChoiceOption()] })
        }
      />
    </Flex>
  );
}

function ScaleCriteriaEditor({
  question,
  templateFormat,
  errors,
  isDisabled,
  onTouch,
  onChange,
}: CriteriaProps) {
  const moveLevel = (fromIndex: number, toIndex: number) => {
    if (toIndex < 0 || toIndex >= question.levels.length) return;
    const levels = [...question.levels];
    const [level] = levels.splice(fromIndex, 1);
    levels.splice(toIndex, 0, level);
    onChange({ levels });
  };
  const canAddLevel = question.levels.length < MAX_SCALE_LEVELS;
  // Removing a level removes the focused button; focus moves to "Add level".
  const addLevelButtonRef = useRef<HTMLButtonElement>(null);
  return (
    <Flex direction="column" gap="size-100">
      <div css={levelRowCSS}>
        <span />
        <CriteriaLabel>Level, low to high</CriteriaLabel>
        <CriteriaLabel>Rubric</CriteriaLabel>
      </div>
      <ol css={listCSS} aria-label="Scale levels">
        {question.levels.map((level, levelIndex) => {
          const levelError = errors?.levelLabels?.[level.id];
          return (
            <li key={level.id} css={levelRowCSS}>
              <Text size="S" color="text-700" fontFamily="mono">
                {levelIndex}
              </Text>
              <TextField
                size="S"
                aria-label={`Level ${levelIndex} label`}
                value={level.label}
                onChange={(label) =>
                  onChange({
                    levels: question.levels.map((candidate) =>
                      candidate.id === level.id
                        ? { ...candidate, label }
                        : candidate
                    ),
                  })
                }
                onBlur={() => onTouch(decisionFieldId.level(level.id))}
                isDisabled={isDisabled}
                isInvalid={!!levelError}
              >
                <Input
                  placeholder={
                    levelIndex === 0
                      ? "e.g. Low"
                      : levelIndex === question.levels.length - 1
                        ? "e.g. High"
                        : "Label"
                  }
                />
                {levelError ? <FieldError>{levelError}</FieldError> : null}
              </TextField>
              <div css={trailingCellCSS}>
                <TemplateInput
                  key={level.id}
                  aria-label={`Level ${levelIndex} description`}
                  templateFormat={templateFormat}
                  defaultValue={level.description}
                  placeholder="Rubric (optional)"
                  readOnly={isDisabled}
                  onChange={(description) =>
                    onChange({
                      levels: question.levels.map((candidate) =>
                        candidate.id === level.id
                          ? { ...candidate, description }
                          : candidate
                      ),
                    })
                  }
                />
                <Button
                  size="S"
                  aria-label={`Move level ${levelIndex} up`}
                  leadingVisual={<Icon svg={<Icons.ArrowUp />} />}
                  isDisabled={isDisabled || levelIndex === 0}
                  onPress={() => moveLevel(levelIndex, levelIndex - 1)}
                />
                <Button
                  size="S"
                  aria-label={`Move level ${levelIndex} down`}
                  leadingVisual={<Icon svg={<Icons.ArrowDown />} />}
                  isDisabled={
                    isDisabled || levelIndex === question.levels.length - 1
                  }
                  onPress={() => moveLevel(levelIndex, levelIndex + 1)}
                />
                {levelIndex >= MIN_SCALE_LEVELS ? (
                  <Button
                    size="S"
                    aria-label={`Remove level ${levelIndex}`}
                    leadingVisual={<Icon svg={<Icons.Trash />} />}
                    isDisabled={isDisabled}
                    onPress={() => {
                      onChange({
                        levels: question.levels.filter(
                          (candidate) => candidate.id !== level.id
                        ),
                      });
                      addLevelButtonRef.current?.focus();
                    }}
                  />
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>
      <ListError>{errors?.levels}</ListError>
      <AddRowButton
        ref={addLevelButtonRef}
        label="Add level"
        isDisabled={isDisabled || !canAddLevel}
        onPress={() =>
          onChange({ levels: [...question.levels, createScaleLevel()] })
        }
      />
    </Flex>
  );
}

function PredicateCriteriaEditor({
  question,
  templateFormat,
  isDisabled,
  onChange,
}: Omit<CriteriaProps, "errors" | "onTouch">) {
  return (
    <Flex direction="column" gap="size-100">
      <CriteriaLabel>Criteria (optional)</CriteriaLabel>
      <div css={twoUpCSS}>
        <TemplateInput
          key={`${question.id}-true`}
          aria-label="True when"
          templateFormat={templateFormat}
          defaultValue={question.predicate.trueDescription}
          placeholder="true when…"
          readOnly={isDisabled}
          onChange={(trueDescription) =>
            onChange({ predicate: { ...question.predicate, trueDescription } })
          }
        />
        <TemplateInput
          key={`${question.id}-false`}
          aria-label="False when"
          templateFormat={templateFormat}
          defaultValue={question.predicate.falseDescription}
          placeholder="false when…"
          readOnly={isDisabled}
          onChange={(falseDescription) =>
            onChange({ predicate: { ...question.predicate, falseDescription } })
          }
        />
      </div>
    </Flex>
  );
}
