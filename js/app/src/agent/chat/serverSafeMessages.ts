import type {
  CustomContentUIPart,
  Experimental_SteeringMessageUIPart,
  ReasoningFileUIPart,
} from "ai";
import { isCustomContentUIPart, isReasoningFileUIPart } from "ai";

import type { AgentUIMessage, AgentUIMessagePart } from "./types";

type ServerSafeUIPart = Exclude<
  AgentUIMessagePart,
  CustomContentUIPart | Experimental_SteeringMessageUIPart | ReasoningFileUIPart
>;

/**
 * An {@link AgentUIMessage} without the part kinds introduced in ai SDK v7
 * (`custom` content, reasoning-file and steering-message parts), matching the message shape the
 * Phoenix server's OpenAPI schema models.
 */
export type ServerSafeUIMessage = Omit<AgentUIMessage, "parts"> & {
  parts: ServerSafeUIPart[];
};

/**
 * Strip the part kinds introduced in ai SDK v7 (`CustomContentUIPart`,
 * `ReasoningFileUIPart` and steering-message parts) from messages before sending them to the Phoenix
 * server, whose message schema does not model them.
 */
export function toServerSafeUIMessages(
  messages: AgentUIMessage[]
): ServerSafeUIMessage[] {
  return messages.map((message) => ({
    ...message,
    parts: message.parts.filter(
      (part): part is ServerSafeUIPart =>
        !isCustomContentUIPart(part) &&
        !isReasoningFileUIPart(part) &&
        part.type !== "steering-message"
    ),
  }));
}
