import { isTextUIPart } from "ai";
import {
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { useInteractOutside } from "react-aria";

import {
  getAssistantMessageMetadata,
  type AgentUIMessage,
} from "@phoenix/agent/chat/types";
import { authApiFetch } from "@phoenix/api/authApiFetch";
import { isRedirectingToLoginError } from "@phoenix/authFetch";
import {
  Alert,
  Button,
  Dialog,
  Flex,
  Form,
  Label,
  Popover,
  PopoverArrow,
  Text,
  TextArea,
  TextField,
  View,
} from "@phoenix/components";
import { MessageAction } from "@phoenix/components/ai/message/MessageAction";
import { MessageActions } from "@phoenix/components/ai/message/MessageActions";
import { MessageCopyAction } from "@phoenix/components/ai/message/MessageCopyAction";
import { MessageToolbar } from "@phoenix/components/ai/message/MessageToolbar";
import { Icon, Icons } from "@phoenix/components/core/icon";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import { useViewer } from "@phoenix/contexts/ViewerContext";
import { prependBasename } from "@phoenix/utils/routingUtils";

/**
 * Annotation name used for both span- and trace-level user feedback on
 * assistant messages. Matches the annotation config expected by the Phoenix
 * backend and should stay in sync with any server-side consumers.
 */
const FEEDBACK_ANNOTATION_NAME = "user_feedback";

type AssistantFeedback = "positive" | "negative";

/**
 * Shared shape of the annotation payload sent to the Phoenix REST API. Fields
 * use snake_case because that is what the `/v1/*_annotations` endpoints
 * expect on the wire.
 */
type AnnotationPayloadBase = {
  annotator_kind: "HUMAN";
  identifier: string;
  metadata: Record<string, string>;
  name: string;
  result: {
    label: AssistantFeedback;
    score: number;
    explanation?: string;
  };
};

type SpanAnnotationPayload = AnnotationPayloadBase & { span_id: string };
type TraceAnnotationPayload = AnnotationPayloadBase & { trace_id: string };

/**
 * Concatenates all text parts of an assistant message into a single string.
 * Non-text parts (tool calls, etc.) are ignored, so the result is what a
 * human would read as the assistant's response.
 */
function getAssistantMessageText(message: AgentUIMessage) {
  return message.parts
    .filter(isTextUIPart)
    .map((part) => part.text)
    .join("");
}

/**
 * Maps a thumbs-up/thumbs-down verdict to the `{ label, score }` result shape
 * expected by the annotation API. Positive feedback scores 1, negative 0.
 */
function toFeedbackResult(feedback: AssistantFeedback) {
  return feedback === "positive"
    ? { label: "positive" as const, score: 1 }
    : { label: "negative" as const, score: 0 };
}

/**
 * Longest plain-text error body shown as is. Longer bodies, such as a proxy's
 * HTML error page, would flood the popover.
 */
const MAX_PLAIN_TEXT_ERROR_LENGTH = 200;

/**
 * Best-effort extraction of a human-readable error message from a failed
 * annotation request. openapi-fetch has already read the response body into
 * `error`, so the body cannot be read again here. A body that is not JSON
 * arrives as raw text and is shown only when it is short plain text. FastAPI
 * validation errors carry `detail` as a list of `{ msg }` entries. Falls back
 * to the status code if no message can be found.
 */
function getAnnotationErrorMessage({
  error,
  status,
}: {
  error: unknown;
  status: number;
}) {
  if (typeof error === "string") {
    const text = error.trim();
    if (
      text.length > 0 &&
      text.length <= MAX_PLAIN_TEXT_ERROR_LENGTH &&
      !text.includes("<")
    ) {
      return text;
    }
  }
  if (typeof error === "object" && error !== null && "detail" in error) {
    const { detail } = error;
    if (typeof detail === "string" && detail.length > 0) {
      return detail;
    }
    if (Array.isArray(detail)) {
      const messages = detail.flatMap((entry: unknown) =>
        typeof entry === "object" &&
        entry !== null &&
        "msg" in entry &&
        typeof entry.msg === "string"
          ? [entry.msg]
          : []
      );
      if (messages.length > 0) {
        return messages.join("; ");
      }
    }
  }
  return `Request failed with status ${status}`;
}

/**
 * POSTs a single annotation to the given Phoenix endpoint and waits for the
 * write to complete (`sync=true`) so the caller knows it was persisted.
 * Throws with a descriptive message on non-2xx responses.
 */
async function postAnnotation(
  args:
    | { endpoint: "/v1/span_annotations"; payload: SpanAnnotationPayload }
    | { endpoint: "/v1/trace_annotations"; payload: TraceAnnotationPayload }
) {
  const params = { query: { sync: true } } as const;
  const { response, error } =
    args.endpoint === "/v1/span_annotations"
      ? await authApiFetch.POST("/v1/span_annotations", {
          params,
          body: { data: [args.payload] },
        })
      : await authApiFetch.POST("/v1/trace_annotations", {
          params,
          body: { data: [args.payload] },
        });

  if (!response.ok) {
    throw new Error(
      getAnnotationErrorMessage({ error, status: response.status })
    );
  }
}

/**
 * Deletes `user_feedback` annotations with the given identifier from both the
 * span and trace annotation tables. Used to undo a previously submitted
 * thumbs-up/down. The identifier is scoped to a single user+message pair so
 * `delete_all=true` only removes that one annotation.
 * Throws with a descriptive message on non-2xx responses.
 */
async function deleteAnnotations(args: {
  projectName: string;
  identifier: string;
}) {
  const { projectName, identifier } = args;
  const query = {
    name: FEEDBACK_ANNOTATION_NAME,
    identifier,
    annotator_kind: "HUMAN" as const,
    delete_all: true,
  };
  const path = { project_identifier: projectName };

  const [
    { response: spanResponse, error: spanError },
    { response: traceResponse, error: traceError },
  ] = await Promise.all([
    authApiFetch.DELETE("/v1/projects/{project_identifier}/span_annotations", {
      params: { path, query },
    }),
    authApiFetch.DELETE("/v1/projects/{project_identifier}/trace_annotations", {
      params: { path, query },
    }),
  ]);

  if (!spanResponse.ok) {
    throw new Error(
      getAnnotationErrorMessage({
        error: spanError,
        status: spanResponse.status,
      })
    );
  }
  if (!traceResponse.ok) {
    throw new Error(
      getAnnotationErrorMessage({
        error: traceError,
        status: traceResponse.status,
      })
    );
  }
}

/**
 * Writes a `user_feedback` annotation to both the root span and the trace.
 * Throws if either write fails.
 */
async function postFeedbackAnnotations(args: {
  feedback: AssistantFeedback;
  explanation?: string;
  identifier: string;
  messageId: string;
  sessionId: string;
  turnTraceContext: { traceId: string; rootSpanId: string };
}) {
  const { feedback, explanation, identifier, messageId, sessionId } = args;
  const { traceId, rootSpanId } = args.turnTraceContext;
  const base = {
    annotator_kind: "HUMAN" as const,
    identifier,
    metadata: {
      assistant_message_id: messageId,
      feedback,
      root_span_id: rootSpanId,
      session_id: sessionId,
      trace_id: traceId,
    },
    name: FEEDBACK_ANNOTATION_NAME,
    result: { ...toFeedbackResult(feedback), explanation },
  };
  await Promise.all([
    postAnnotation({
      endpoint: "/v1/span_annotations",
      payload: { ...base, span_id: rootSpanId },
    }),
    postAnnotation({
      endpoint: "/v1/trace_annotations",
      payload: { ...base, trace_id: traceId },
    }),
  ]);
}

/**
 * Popover form that adds an optional explanation to positive feedback that
 * was already saved.
 */
function PositiveFeedbackExplanationForm({
  onSubmitExplanation,
  onClose,
}: {
  onSubmitExplanation: (explanation: string) => Promise<void>;
  onClose: () => void;
}) {
  const [explanation, setExplanation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const hasExplanation = explanation.trim().length > 0;
  const textAreaRef = useRef<HTMLTextAreaElement>(null);

  // Send disables itself while saving, which drops focus; bring it back so a
  // keyboard user can read the error, retry, or press Escape
  useEffect(() => {
    if (error) {
      textAreaRef.current?.focus();
    }
  }, [error]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!hasExplanation) {
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      await onSubmitExplanation(explanation.trim());
      onClose();
    } catch (submitError) {
      if (isRedirectingToLoginError(submitError)) {
        return;
      }
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Failed to save the explanation"
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  // Escape is handled here rather than by the popover so that it, like Skip
  // and Send, returns focus to thumbs up
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    if (!isSubmitting) {
      onClose();
    }
  };

  return (
    // Wraps the whole dialog so Escape also works when the dialog itself has
    // focus, such as after a click on its padding
    <div onKeyDown={handleKeyDown}>
      <Dialog aria-label="Explain positive feedback">
        <Form onSubmit={handleSubmit}>
          <View padding="size-200">
            <Flex direction="column" gap="size-100">
              {error ? <Alert variant="danger">{error}</Alert> : null}
              <TextField
                value={explanation}
                onChange={setExplanation}
                isDisabled={isSubmitting}
                autoFocus
              >
                <Label>What was good about this response?</Label>
                <TextArea ref={textAreaRef} rows={3} />
                <Text slot="description">
                  Optional. Your thumbs-up is already saved.
                </Text>
              </TextField>
              <Flex direction="row" justifyContent="end" gap="size-100">
                <Button
                  size="S"
                  variant="quiet"
                  onPress={onClose}
                  isDisabled={isSubmitting}
                >
                  Skip
                </Button>
                <Button
                  size="S"
                  type="submit"
                  variant={hasExplanation ? "primary" : "default"}
                  isDisabled={!hasExplanation || isSubmitting}
                >
                  Send
                </Button>
              </Flex>
            </Flex>
          </View>
        </Form>
      </Dialog>
    </div>
  );
}

/**
 * Toolbar rendered below an assistant message with quick actions:
 *
 * - Thumbs up / thumbs down: writes a `user_feedback` annotation to both the
 *   root span and the trace. Clicking the active button again deletes the
 *   annotation (undo). Requires the message to carry `traceId`, `rootSpanId`,
 *   and `sessionId` metadata. After a thumbs up is saved, a popover asks for
 *   an optional explanation, which updates the same annotation.
 * - Copy: copies the assistant's text response to the clipboard.
 * - Trace: opens the associated trace in a new tab. Requires `traceId`.
 *
 * `children` are rendered after the built-in actions in the same toolbar row
 * (e.g. rewind/branch controls), and force the toolbar to render even when the
 * message itself supports no built-in actions.
 *
 * The component silently renders nothing if the message has no text, no
 * metadata capable of supporting any action, and no `children`.
 */
export function AssistantMessageActions({
  message,
  children,
}: {
  message: AgentUIMessage;
  children?: ReactNode;
}) {
  const { viewer } = useViewer();
  const storeLocalTraces = useAgentContext(
    (state) => state.observability.storeLocalTraces
  );
  const assistantProjectName = useAgentContext(
    (state) => state.agentsConfig.assistantProjectName
  );
  const [selectedFeedback, setSelectedFeedback] =
    useState<AssistantFeedback | null>(null);
  const [isSubmittingFeedback, setIsSubmittingFeedback] = useState(false);
  const [isExplanationOpen, setIsExplanationOpen] = useState(false);
  const thumbsUpRef = useRef<HTMLButtonElement>(null);
  const explanationPopoverRef = useRef<HTMLDivElement | null>(null);
  const shouldRestoreFocusRef = useRef(false);
  // Skip, Escape and Send end the prompt from inside it, so focus returns to
  // thumbs up. React Aria would restore it to the body, where it was when the
  // popover opened because thumbs up is disabled while its rating saves, so
  // focus is moved once the popover has unmounted. A press elsewhere or a
  // blur closes without this and leaves focus where the user put it.
  const finishExplanation = () => {
    shouldRestoreFocusRef.current = true;
    setIsExplanationOpen(false);
  };
  const setExplanationPopoverRef = useCallback(
    (node: HTMLDivElement | null) => {
      explanationPopoverRef.current = node;
      if (node == null && shouldRestoreFocusRef.current) {
        shouldRestoreFocusRef.current = false;
        thumbsUpRef.current?.focus();
      }
    },
    []
  );
  const handleExplanationOpenChange = (isOpen: boolean) => {
    // Stay open while saving so a failed save can still show its error
    if (isOpen || isSubmittingFeedback) {
      return;
    }
    setIsExplanationOpen(false);
  };
  // The prompt is optional, so a press elsewhere closes it and still does
  // what it was aimed at, such as Copy or focusing the chat input
  useInteractOutside({
    ref: explanationPopoverRef,
    isDisabled: !isExplanationOpen,
    onInteractOutside: () => {
      handleExplanationOpenChange(false);
    },
  });

  const messageText = getAssistantMessageText(message);
  const hasMessageText = messageText.trim().length > 0;
  const metadata = getAssistantMessageMetadata(message);
  const turnTraceContext = metadata?.turnTraceContext;
  const canAnnotate = storeLocalTraces && turnTraceContext != null;
  const canOpenTrace = storeLocalTraces && turnTraceContext != null;

  if (!hasMessageText && !canAnnotate && !canOpenTrace && !children) {
    return null;
  }

  const handleOpenTrace = () => {
    if (!canOpenTrace || !turnTraceContext) {
      return;
    }
    window.open(
      prependBasename(
        `/redirects/traces/${encodeURIComponent(turnTraceContext.traceId)}`
      ),
      "_blank",
      "noopener,noreferrer"
    );
  };

  // Combining username with message id scopes the identifier to one
  // user+message pair. Re-submitting upserts the existing record, and the
  // delete path can safely use delete_all=true without touching other messages.
  const identifier = `${viewer?.username ?? "anon"}:${message.id}`;

  const handleFeedback = async (feedback: AssistantFeedback) => {
    if (!canAnnotate || !turnTraceContext || isSubmittingFeedback) {
      return;
    }
    const { sessionId } = metadata;
    setIsExplanationOpen(false);

    setIsSubmittingFeedback(true);

    if (selectedFeedback === feedback) {
      // Undo: clicking the already-active button removes the annotation.
      try {
        await deleteAnnotations({
          projectName: assistantProjectName,
          identifier,
        });
        setSelectedFeedback(null);
      } catch {
        // Swallow errors; UI state simply won't reflect the undo.
      } finally {
        setIsSubmittingFeedback(false);
      }
      return;
    }

    try {
      await postFeedbackAnnotations({
        feedback,
        identifier,
        messageId: message.id,
        sessionId,
        turnTraceContext,
      });
      setSelectedFeedback(feedback);
      setIsExplanationOpen(feedback === "positive");
    } catch {
      // Swallow errors; UI state simply won't reflect the feedback.
    } finally {
      setIsSubmittingFeedback(false);
    }
  };

  const handleSubmitExplanation = async (explanation: string) => {
    if (!metadata || !turnTraceContext) {
      throw new Error("This response can no longer take feedback.");
    }
    if (selectedFeedback !== "positive" || isSubmittingFeedback) {
      throw new Error("Your rating changed, so the explanation was not saved.");
    }
    // Shares the feedback flag so the rating buttons stay disabled until the
    // explanation is saved; a rating change cannot land before it and be
    // overwritten by its positive label.
    setIsSubmittingFeedback(true);
    try {
      await postFeedbackAnnotations({
        feedback: "positive",
        explanation,
        identifier,
        messageId: message.id,
        sessionId: metadata.sessionId,
        turnTraceContext,
      });
    } finally {
      setIsSubmittingFeedback(false);
    }
  };

  return (
    <MessageToolbar>
      <MessageActions>
        {canAnnotate ? (
          <MessageAction
            ref={thumbsUpRef}
            label="Thumbs up"
            // Keeps the toolbar visible while the popover it anchors is open
            aria-expanded={isExplanationOpen || undefined}
            tooltip={
              selectedFeedback === "positive"
                ? "Undo helpful feedback"
                : "Mark this response as helpful"
            }
            isDisabled={isSubmittingFeedback}
            onPress={() => {
              void handleFeedback("positive");
            }}
          >
            <Icon
              svg={<Icons.ThumbsUp />}
              color={selectedFeedback === "positive" ? "blue-700" : "inherit"}
            />
          </MessageAction>
        ) : null}
        {canAnnotate ? (
          <MessageAction
            label="Thumbs down"
            tooltip={
              selectedFeedback === "negative"
                ? "Undo unhelpful feedback"
                : "Mark this response as unhelpful"
            }
            isDisabled={isSubmittingFeedback}
            onPress={() => {
              void handleFeedback("negative");
            }}
          >
            <Icon
              svg={<Icons.ThumbsDown />}
              color={selectedFeedback === "negative" ? "red-700" : "inherit"}
            />
          </MessageAction>
        ) : null}
        {hasMessageText ? <MessageCopyAction text={messageText} /> : null}
        {canOpenTrace ? (
          <MessageAction
            label="Trace"
            tooltip="Open the trace for this response"
            onPress={handleOpenTrace}
          >
            <Icon svg={<Icons.Trace />} />
          </MessageAction>
        ) : null}
        {children}
      </MessageActions>
      <Popover
        ref={setExplanationPopoverRef}
        triggerRef={thumbsUpRef}
        isOpen={isExplanationOpen}
        onOpenChange={handleExplanationOpenChange}
        // Non-modal so the rest of the page stays usable while it is open
        isNonModal
        isKeyboardDismissDisabled
        placement="bottom start"
        style={{ width: "min(320px, calc(100vw - 32px))" }}
      >
        <PopoverArrow />
        <PositiveFeedbackExplanationForm
          onSubmitExplanation={handleSubmitExplanation}
          onClose={finishExplanation}
        />
      </Popover>
    </MessageToolbar>
  );
}
