import { useCallback } from "react";

import { useAgentContext } from "@phoenix/contexts/AgentContext";

/**
 * Returns a function that opens a persisted agent session in the chat panel,
 * loading its transcript so the conversation can be read or continued.
 */
export function useOpenAgentSession() {
  const setActiveSession = useAgentContext((state) => state.setActiveSession);
  const setIsOpen = useAgentContext((state) => state.setIsOpen);
  return useCallback(
    (agentSessionId: string) => {
      setActiveSession(agentSessionId);
      setIsOpen(true);
    },
    [setActiveSession, setIsOpen]
  );
}
