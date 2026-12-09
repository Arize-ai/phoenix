import type { Dispatch } from "react";
import { useEffect, useReducer, useRef, useState } from "react";

import { useInterval } from "@phoenix/hooks";
import { assertUnreachable } from "@phoenix/typeUtils";

import type { QrSignInClaimantClient } from "./qrSignInApi";
import {
  approveQrSignInRequest,
  createQrSignInRequest,
  deleteQrSignInRequest,
  fetchQrSignInRequestStatus,
  replaceQrSignInCode,
} from "./qrSignInApi";

const POLL_INTERVAL_MS = 2000;
const CODE_REPLACEMENT_RETRY_INTERVAL_MS = 2000;

type PendingQrSignInRequest = {
  status: "pending";
  requestId: number;
  code: string;
  /** How long to show the code before replacing it with a new one */
  displaySeconds: number;
};

export type QrSignInRequestState =
  | { status: "creating" }
  | PendingQrSignInRequest
  | {
      status: "claimed";
      requestId: number;
      claimantUserAgent: string | null;
      claimantIpAddress: string | null;
      claimantClient: QrSignInClaimantClient | null;
    }
  | { status: "approved" }
  | { status: "expired" }
  | { status: "failed"; message: string };

type QrSignInRequestAction =
  | { type: "creationStarted" }
  | {
      type: "requestCreated";
      requestId: number;
      code: string;
      displaySeconds: number;
    }
  | { type: "creationFailed" }
  | {
      type: "codeReplaced";
      requestId: number;
      code: string;
      displaySeconds: number;
    }
  | {
      type: "requestClaimed";
      requestId: number;
      claimantUserAgent: string | null;
      claimantIpAddress: string | null;
      claimantClient: QrSignInClaimantClient | null;
    }
  | { type: "requestExpired"; requestId: number }
  | { type: "requestApproved"; requestId: number }
  | { type: "requestFailed"; requestId: number; message: string }
  | { type: "requestCancelled" };

/**
 * The state is null while no request is on display. An action that carries a
 * requestId changes the state only while that request is on display, so a
 * late response for an earlier request has no effect.
 */
function reduceQrSignInRequestState(
  state: QrSignInRequestState | null,
  action: QrSignInRequestAction
): QrSignInRequestState | null {
  switch (action.type) {
    case "creationStarted":
      return { status: "creating" };
    case "requestCreated":
      return {
        status: "pending",
        requestId: action.requestId,
        code: action.code,
        displaySeconds: action.displaySeconds,
      };
    case "creationFailed":
      return {
        status: "failed",
        message: "Phoenix could not create a QR code.",
      };
    case "requestCancelled":
      return null;
  }
  const isRequestOnDisplay =
    (state?.status === "pending" || state?.status === "claimed") &&
    state.requestId === action.requestId;
  if (!isRequestOnDisplay) {
    return state;
  }
  switch (action.type) {
    case "codeReplaced":
      return state.status === "pending"
        ? { ...state, code: action.code, displaySeconds: action.displaySeconds }
        : state;
    case "requestClaimed":
      return state.status === "pending"
        ? {
            status: "claimed",
            requestId: action.requestId,
            claimantUserAgent: action.claimantUserAgent,
            claimantIpAddress: action.claimantIpAddress,
            claimantClient: action.claimantClient,
          }
        : state;
    case "requestExpired":
      return { status: "expired" };
    case "requestApproved":
      return { status: "approved" };
    case "requestFailed":
      return { status: "failed", message: action.message };
    default:
      return assertUnreachable(action);
  }
}

/**
 * Replaces the code of a pending request with a new one each time its display
 * time ends. A replacement that fails is tried again after a short time,
 * because the server expires a code soon after its display time.
 */
function useCodeReplacement({
  pendingRequest,
  dispatch,
}: {
  pendingRequest: PendingQrSignInRequest | null;
  dispatch: Dispatch<QrSignInRequestAction>;
}) {
  const [codeWithFailedReplacement, setCodeWithFailedReplacement] = useState<
    string | null
  >(null);
  // Two replacements at the same time could show a code that the server has
  // already replaced.
  const isReplacingCodeRef = useRef(false);

  const replaceCode = async ({ requestId, code }: PendingQrSignInRequest) => {
    if (isReplacingCodeRef.current) {
      return;
    }
    isReplacingCodeRef.current = true;
    try {
      const replacedCode = await replaceQrSignInCode(requestId);
      // Without a new code, the request was claimed or is gone. The status
      // poll reports both.
      if (replacedCode != null) {
        dispatch({ type: "codeReplaced", requestId, ...replacedCode });
      }
    } catch {
      setCodeWithFailedReplacement(code);
    } finally {
      isReplacingCodeRef.current = false;
    }
  };

  const getReplacementIntervalMs = () => {
    if (pendingRequest == null) {
      return null;
    }
    return pendingRequest.code === codeWithFailedReplacement
      ? CODE_REPLACEMENT_RETRY_INTERVAL_MS
      : pendingRequest.displaySeconds * 1000;
  };
  useInterval(() => {
    if (pendingRequest != null) {
      replaceCode(pendingRequest);
    }
  }, getReplacementIntervalMs());
}

/**
 * The sign-in request that the signed-in device shows as a QR code: its state
 * and the actions of the user on it. The state is null until a request is
 * started and after it is cancelled.
 */
export function useQrSignInRequest() {
  const [state, dispatch] = useReducer(reduceQrSignInRequestState, null);
  // The request to delete on cancellation. An approved request is left in
  // place: the other device still has to redeem it.
  const cancellableRequestIdRef = useRef<number | null>(null);
  // Identifies the newest attempt to create a request, so that a response
  // that arrives after a cancellation or a newer attempt is discarded.
  const latestCreationIdRef = useRef(0);

  const startNewRequest = () => {
    const creationId = ++latestCreationIdRef.current;
    const isLatestCreation = () => creationId === latestCreationIdRef.current;
    dispatch({ type: "creationStarted" });
    createQrSignInRequest().then(
      (createdRequest) => {
        if (!isLatestCreation()) {
          deleteQrSignInRequest(createdRequest.requestId);
          return;
        }
        cancellableRequestIdRef.current = createdRequest.requestId;
        dispatch({ type: "requestCreated", ...createdRequest });
      },
      () => {
        if (isLatestCreation()) {
          dispatch({ type: "creationFailed" });
        }
      }
    );
  };

  const cancelRequest = () => {
    latestCreationIdRef.current += 1;
    const requestId = cancellableRequestIdRef.current;
    if (requestId != null) {
      cancellableRequestIdRef.current = null;
      deleteQrSignInRequest(requestId);
    }
    dispatch({ type: "requestCancelled" });
  };

  // A component that goes away while the request is on display, for example
  // when the user selects the Back button of the browser, cannot call
  // cancelRequest itself.
  useEffect(() => cancelRequest, []);

  const approveRequest = async ({
    requestId,
    confirmationCode,
  }: {
    requestId: number;
    confirmationCode: string;
  }) => {
    // The server cancels the request when the number is wrong, so there is
    // nothing left to delete whatever the outcome.
    cancellableRequestIdRef.current = null;
    try {
      const isApproved = await approveQrSignInRequest({
        requestId,
        confirmationCode,
      });
      dispatch(
        isApproved
          ? { type: "requestApproved", requestId }
          : {
              type: "requestFailed",
              requestId,
              message:
                "The number did not match or the request expired. The other device was not signed in.",
            }
      );
    } catch {
      dispatch({
        type: "requestFailed",
        requestId,
        message: "Phoenix could not approve the sign-in request.",
      });
    }
  };

  const denyRequest = (requestId: number) => {
    cancellableRequestIdRef.current = null;
    deleteQrSignInRequest(requestId);
    dispatch({
      type: "requestFailed",
      requestId,
      message: "You denied the request. The other device was not signed in.",
    });
  };

  const pollRequestStatus = async (requestId: number) => {
    const requestStatus = await fetchQrSignInRequestStatus(requestId);
    if (requestStatus.status === "gone") {
      if (cancellableRequestIdRef.current === requestId) {
        cancellableRequestIdRef.current = null;
      }
      dispatch({ type: "requestExpired", requestId });
    } else if (requestStatus.status === "claimed") {
      dispatch({ type: "requestClaimed", requestId, ...requestStatus });
    }
  };
  const polledRequestId =
    state?.status === "pending" || state?.status === "claimed"
      ? state.requestId
      : null;
  useInterval(
    () => {
      if (polledRequestId != null) {
        // A failed poll is retried on the next interval.
        pollRequestStatus(polledRequestId).catch(() => {});
      }
    },
    polledRequestId != null ? POLL_INTERVAL_MS : null
  );

  useCodeReplacement({
    pendingRequest: state?.status === "pending" ? state : null,
    dispatch,
  });

  return { state, startNewRequest, cancelRequest, approveRequest, denyRequest };
}
