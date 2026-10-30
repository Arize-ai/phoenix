import { css } from "@emotion/react";
import { Suspense, useCallback, useMemo } from "react";

import {
  Button,
  DialogTrigger,
  Flex,
  Icon,
  Icons,
  Loading,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  ViewportModal,
  ViewportModalOverlay,
  View,
} from "@phoenix/components";
import { AlphabeticIndexIcon } from "@phoenix/components/AlphabeticIndexIcon";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import { DecisionPromptEditor } from "@phoenix/pages/playground/DecisionPromptEditor";
import { DuplicateAsChatButton } from "@phoenix/pages/playground/DuplicateAsChatButton";
import { fetchPlaygroundPromptAsInstance } from "@phoenix/pages/playground/fetchPlaygroundPrompt";
import { PlaygroundChatTemplate } from "@phoenix/pages/playground/PlaygroundChatTemplate";
import {
  PlaygroundInstanceDeleteButton,
  PlaygroundInstanceModelControls,
} from "@phoenix/pages/playground/PlaygroundInstanceControls";
import { PromptMenu } from "@phoenix/pages/playground/PromptMenu";
import { SaveDecisionDialog } from "@phoenix/pages/playground/SaveDecisionDialog";
import { TaskMenu } from "@phoenix/pages/playground/TaskMenu";
import { UpsertPromptFromTemplateDialog } from "@phoenix/pages/playground/UpsertPromptFromTemplateDialog";
import { isDecisionInstance } from "@phoenix/store/playground";

import type { PlaygroundInstanceProps } from "./types";

interface PlaygroundTemplateProps extends PlaygroundInstanceProps {
  appendedMessagesPath?: string | null;
  availablePaths: string[] | undefined;
  /**
   * Pick the task with the playground page's task menu (prompts, decisions,
   * evaluators, new drafts) instead of the prompt-only menu the evaluator dialogs use.
   */
  taskMenu?: boolean;
  /** Enable the Decision tab in this instance's model menu. */
  supportsDecisionModels?: boolean;
  /** Shown above the Decision tab's providers; see {@link ModelMenu}. */
  decisionTabNotice?: string;
}

export function PlaygroundTemplate(props: PlaygroundTemplateProps) {
  const instanceId = props.playgroundInstanceId;
  const updateInstance = usePlaygroundContext((state) => state.updateInstance);
  const loadInstance = usePlaygroundContext((state) => state.loadInstance);
  const detachPrompt = usePlaygroundContext((state) => state.detachPrompt);
  const setTemplateFormat = usePlaygroundContext(
    (state) => state.setTemplateFormat
  );
  const instances = usePlaygroundContext((state) => state.instances);
  const instance = instances.find((instance) => instance.id === instanceId);
  const index = instances.findIndex((instance) => instance.id === instanceId);
  const isDecision = usePlaygroundContext((state) =>
    isDecisionInstance(
      state.instances.find((candidate) => candidate.id === instanceId)
    )
  );
  const prompt = instance?.prompt;
  const promptId = prompt?.id;
  const promptName = prompt?.name;
  const promptVersionId = prompt?.version;
  const promptTagName = prompt?.tag ?? null;
  const dirty = usePlaygroundContext(
    (state) => state.dirtyInstances[instanceId]
  );

  const onChangePrompt = useCallback(
    async ({
      promptId,
      promptVersionId,
      promptTagName,
    }: {
      promptId: string | null;
      promptVersionId: string | null;
      promptTagName: string | null;
    }) => {
      if (!promptId && !promptVersionId && !promptTagName) {
        detachPrompt(instanceId);
        return;
      }

      const response = await fetchPlaygroundPromptAsInstance({
        promptId,
        promptVersionId,
        tagName: promptTagName,
      });
      if (response) {
        if (instances.length <= 1) {
          setTemplateFormat(
            response.promptVersion.templateFormat as Parameters<
              typeof setTemplateFormat
            >[0]
          );
        }
        loadInstance({ instanceId, instance: response.instance });
      }
    },
    [
      instanceId,
      instances.length,
      updateInstance,
      loadInstance,
      setTemplateFormat,
      detachPrompt,
    ]
  );

  if (!instance) {
    throw new Error(`Playground instance ${instanceId} not found`);
  }

  // A prompt is "selected" in the PromptMenu when both a promptId and promptVersionId
  // are available in the instance
  const promptMenuValue = useMemo(() => {
    if (!promptId || !promptName || !promptVersionId) return null;
    return {
      promptId,
      promptName,
      promptVersionId,
      promptTagName,
    };
  }, [promptId, promptName, promptVersionId, promptTagName]);

  const { disablePromptMenu, disablePromptSave, disableAlphabeticIndex } =
    props;

  return (
    <>
      <Flex direction="row" justifyContent="space-between">
        <Flex
          direction="row"
          gap="size-100"
          alignItems="center"
          marginEnd="size-100"
          minWidth={0}
          flex="1 1 auto"
          css={css`
            overflow: hidden;
          `}
        >
          {!disableAlphabeticIndex ? (
            <View flex="none">
              <AlphabeticIndexIcon index={index} />
            </View>
          ) : null}
          {/* The task menu picks prompts and decisions alike; the prompt-only
              menu has nothing to offer a decision. */}
          {disablePromptMenu ? null : props.taskMenu ? (
            // A new prompt task fetches its prompt options; without a boundary
            // here that hides the whole playground until they arrive.
            <Suspense fallback={<Loading size="S" />}>
              <TaskMenu instanceId={instanceId} />
            </Suspense>
          ) : !isDecision ? (
            <PromptMenu value={promptMenuValue} onChange={onChangePrompt} />
          ) : null}
          {disablePromptSave ? null : isDecision ? (
            <SaveDecisionButton dirty={dirty} instanceId={instanceId} />
          ) : (
            <SaveButton instanceId={instanceId} dirty={dirty} />
          )}
        </Flex>
        <Flex direction="row" gap="size-100" flex="none">
          <PlaygroundInstanceModelControls
            instanceId={instanceId}
            disableEphemeralRouting={props.disableEphemeralRouting}
            supportsDecisionModels={props.supportsDecisionModels}
            decisionTabNotice={props.decisionTabNotice}
          />
          {props.disableDuplicate ? null : <DuplicateButton {...props} />}
          {isDecision ? <DuplicateAsChatButton {...props} /> : null}
          {instances.length > 1 ? (
            <PlaygroundInstanceDeleteButton instanceId={instanceId} />
          ) : null}
        </Flex>
      </Flex>
      <View paddingY="size-100">
        {isDecision ? (
          <DecisionPromptEditor
            playgroundInstanceId={instanceId}
            availablePaths={props.availablePaths}
          />
        ) : instance.template.__type === "chat" ? (
          <Suspense>
            <PlaygroundChatTemplate {...props} />
          </Suspense>
        ) : (
          "Completion Template"
        )}
      </View>
    </>
  );
}

/**
 * Add a task that starts as a copy of this one. The page's Add task button
 * copies the first task; this one copies the task it sits on.
 */
function DuplicateButton(props: PlaygroundInstanceProps) {
  const duplicateInstance = usePlaygroundContext(
    (state) => state.duplicateInstance
  );
  const numInstances = usePlaygroundContext((state) => state.instances.length);
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  return (
    <TooltipTrigger>
      <Button
        size="S"
        aria-label="Duplicate this task"
        leadingVisual={<Icon svg={<Icons.CopyPlus />} />}
        isDisabled={numInstances >= NUM_MAX_PLAYGROUND_INSTANCES || isRunning}
        onPress={() => {
          duplicateInstance(props.playgroundInstanceId);
        }}
      />
      <Tooltip>
        <TooltipArrow />
        Duplicate this task
      </Tooltip>
    </TooltipTrigger>
  );
}

type SaveButtonProps = {
  instanceId: number;
  dirty?: boolean;
};

function SaveButton({ instanceId, dirty }: SaveButtonProps) {
  const instance = usePlaygroundContext((state) =>
    state.instances.find((instance) => instance.id === instanceId)
  );
  if (!instance) {
    throw new Error(`Instance ${instanceId} not found`);
  }
  return (
    <DialogTrigger>
      <Button
        variant={dirty ? "primary" : undefined}
        size="S"
        leadingVisual={<Icon svg={<Icons.Save />} />}
        aria-label="Save prompt"
      >
        Prompt
      </Button>
      <ViewportModalOverlay>
        <ViewportModal>
          <UpsertPromptFromTemplateDialog
            instanceId={instanceId}
            selectedPromptId={instance.prompt?.id}
          />
        </ViewportModal>
      </ViewportModalOverlay>
    </DialogTrigger>
  );
}

function SaveDecisionButton({ instanceId, dirty }: SaveButtonProps) {
  return (
    <DialogTrigger>
      <Button
        variant={dirty ? "primary" : undefined}
        size="S"
        leadingVisual={<Icon svg={<Icons.Save />} />}
        aria-label="Save decision"
      >
        Decision
      </Button>
      <ViewportModalOverlay>
        <ViewportModal>
          <SaveDecisionDialog instanceId={instanceId} />
        </ViewportModal>
      </ViewportModalOverlay>
    </DialogTrigger>
  );
}
