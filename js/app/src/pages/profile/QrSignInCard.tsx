import { css, keyframes } from "@emotion/react";
import { QRCodeSVG } from "qrcode.react";
import type { CSSProperties } from "react";
import { useEffect, useRef, useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { authFetch } from "@phoenix/authFetch";
import {
  Alert,
  Button,
  Card,
  Dialog,
  DialogTrigger,
  FieldError,
  Flex,
  Form,
  Input,
  Label,
  Loading,
  Modal,
  ModalOverlay,
  Text,
  TextField,
  View,
} from "@phoenix/components";
import {
  DialogCloseButton,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
} from "@phoenix/components/core/dialog";
import { useInterval } from "@phoenix/hooks";
import { assertUnreachable } from "@phoenix/typeUtils";
import { prependBasename } from "@phoenix/utils/routingUtils";

const REQUESTS_PATH = "/auth/qr-sign-in/requests";
const POLL_INTERVAL_MS = 2000;
const LOOPBACK_HOSTNAMES = ["localhost", "127.0.0.1", "[::1]"];

type QrSignInRequestState =
  | { status: "creating" }
  | {
      status: "pending";
      requestId: number;
      signInUrl: string;
      /** How long to show this code before replacing it with a new one */
      displaySeconds: number;
    }
  | {
      status: "claimed";
      requestId: number;
      claimantUserAgent: string | null;
      claimantIpAddress: string | null;
    }
  | { status: "approved" }
  | { status: "expired" }
  | { status: "failed"; message: string };

type CreatedRequest = { id: number; code: string; display_seconds: number };

type ReplacedCode = { code: string; display_seconds: number };

type RequestStatus = {
  status: "pending" | "claimed" | "approved";
  claimant_user_agent: string | null;
  claimant_ip_address: string | null;
};

type ApprovalFormParams = {
  confirmationCode: string;
};

/**
 * The code travels in the URL fragment, which browsers do not send to the
 * server, so it stays out of access logs and Referer headers.
 */
function createSignInUrl(code: string): string {
  return `${window.location.origin}${prependBasename("/qr-sign-in")}#${code}`;
}

function requestPath(requestId: number): string {
  return prependBasename(`${REQUESTS_PATH}/${requestId}`);
}

export function QrSignInCard() {
  // null while the dialog is closed
  const [state, setState] = useState<QrSignInRequestState | null>(null);
  // The request to cancel when the dialog closes. An approved request is left
  // in place: the other device still has to redeem it.
  const cancellableRequestIdRef = useRef<number | null>(null);
  // Identifies the newest attempt to create a request, so that a response
  // that arrives after the dialog closed or restarted is discarded.
  const latestCreationIdRef = useRef(0);

  const startNewRequest = async () => {
    const creationId = ++latestCreationIdRef.current;
    setState({ status: "creating" });
    try {
      const response = await authFetch(prependBasename(REQUESTS_PATH), {
        method: "POST",
      });
      if (!response.ok) {
        throw new Error("Failed to create the sign-in request");
      }
      const { id, code, display_seconds } =
        (await response.json()) as CreatedRequest;
      if (creationId !== latestCreationIdRef.current) {
        void authFetch(requestPath(id), { method: "DELETE" });
        return;
      }
      cancellableRequestIdRef.current = id;
      setState({
        status: "pending",
        requestId: id,
        signInUrl: createSignInUrl(code),
        displaySeconds: display_seconds,
      });
    } catch {
      if (creationId === latestCreationIdRef.current) {
        setState({
          status: "failed",
          message: "Phoenix could not create a QR code.",
        });
      }
    }
  };

  const cancelRequest = () => {
    latestCreationIdRef.current += 1;
    const requestId = cancellableRequestIdRef.current;
    if (requestId != null) {
      cancellableRequestIdRef.current = null;
      void authFetch(requestPath(requestId), { method: "DELETE" });
    }
  };

  const closeDialog = () => {
    cancelRequest();
    setState(null);
  };

  // Leaving the page with the dialog open, for example with the Back button
  // of the browser, does not call the close handler.
  useEffect(() => cancelRequest, []);

  const activeRequestId =
    state?.status === "pending" || state?.status === "claimed"
      ? state.requestId
      : null;
  const pollRequest = async (requestId: number) => {
    const response = await authFetch(requestPath(requestId));
    if (response.status === 404) {
      if (cancellableRequestIdRef.current === requestId) {
        cancellableRequestIdRef.current = null;
      }
      setState((currentState) =>
        isStateOfRequest({ state: currentState, requestId })
          ? { status: "expired" }
          : currentState
      );
      return;
    }
    if (!response.ok) {
      return;
    }
    const requestStatus = (await response.json()) as RequestStatus;
    if (requestStatus.status === "claimed") {
      setState((currentState) =>
        currentState?.status === "pending" &&
        currentState.requestId === requestId
          ? {
              status: "claimed",
              requestId,
              claimantUserAgent: requestStatus.claimant_user_agent,
              claimantIpAddress: requestStatus.claimant_ip_address,
            }
          : currentState
      );
    }
  };
  useInterval(
    () => {
      if (activeRequestId != null) {
        // A failed poll is retried on the next interval.
        pollRequest(activeRequestId).catch(() => {});
      }
    },
    activeRequestId != null ? POLL_INTERVAL_MS : null
  );

  const pendingState = state?.status === "pending" ? state : null;
  const displayedRequestId = pendingState?.requestId;
  const displayedSignInUrl = pendingState?.signInUrl;
  const displaySeconds = pendingState?.displaySeconds;
  useEffect(() => {
    if (
      displayedRequestId == null ||
      displayedSignInUrl == null ||
      displaySeconds == null
    ) {
      return undefined;
    }
    let isCancelled = false;
    const replaceCode = async () => {
      const response = await authFetch(
        `${requestPath(displayedRequestId)}/code`,
        { method: "POST" }
      );
      if (isCancelled || !response.ok) {
        return;
      }
      const { code, display_seconds } = (await response.json()) as ReplacedCode;
      setState((currentState) =>
        currentState?.status === "pending" &&
        currentState.requestId === displayedRequestId
          ? {
              ...currentState,
              signInUrl: createSignInUrl(code),
              displaySeconds: display_seconds,
            }
          : currentState
      );
    };
    const timeoutId = window.setTimeout(() => {
      // When the code cannot be replaced, the request was claimed or it
      // expires soon. The poll reports both.
      replaceCode().catch(() => {});
    }, displaySeconds * 1000);
    return () => {
      isCancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [displayedRequestId, displayedSignInUrl, displaySeconds]);

  const approveRequest = async ({
    requestId,
    confirmationCode,
  }: {
    requestId: number;
    confirmationCode: string;
  }) => {
    // The server cancels the request when the number is wrong, so there is
    // nothing left to cancel whatever the outcome.
    cancellableRequestIdRef.current = null;
    let outcome: QrSignInRequestState;
    try {
      const response = await authFetch(`${requestPath(requestId)}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmation_code: confirmationCode }),
      });
      // 409 means the request was already approved, for example from
      // another tab that shows the same dialog.
      outcome =
        response.ok || response.status === 409
          ? { status: "approved" }
          : {
              status: "failed",
              message:
                "The number did not match or the request expired. The other device was not signed in.",
            };
    } catch {
      outcome = {
        status: "failed",
        message: "Phoenix could not approve the sign-in request.",
      };
    }
    setState((currentState) =>
      isStateOfRequest({ state: currentState, requestId })
        ? outcome
        : currentState
    );
  };

  const denyRequest = (requestId: number) => {
    cancellableRequestIdRef.current = null;
    void authFetch(requestPath(requestId), { method: "DELETE" });
    setState({
      status: "failed",
      message: "You denied the request. The other device was not signed in.",
    });
  };

  return (
    <Card title="Sign in on another device">
      <View padding="size-200">
        <Flex
          direction="row"
          gap="size-200"
          alignItems="center"
          justifyContent="space-between"
        >
          <Text>
            Show a QR code and scan it with the camera of a phone or tablet to
            sign in there with this account.
          </Text>
          <DialogTrigger
            isOpen={state != null}
            onOpenChange={(isOpen) => {
              if (isOpen) {
                void startNewRequest();
              } else {
                closeDialog();
              }
            }}
          >
            <Button size="S">Show QR code</Button>
            <ModalOverlay isDismissable>
              <Modal size="S">
                <Dialog>
                  <DialogContent>
                    <DialogHeader>
                      <DialogTitle>Sign in on another device</DialogTitle>
                      <DialogTitleExtra>
                        <DialogCloseButton slot="close" />
                      </DialogTitleExtra>
                    </DialogHeader>
                    {state != null && (
                      <QrSignInRequest
                        state={state}
                        onStartNewRequest={() => {
                          void startNewRequest();
                        }}
                        onApprove={approveRequest}
                        onDeny={denyRequest}
                      />
                    )}
                  </DialogContent>
                </Dialog>
              </Modal>
            </ModalOverlay>
          </DialogTrigger>
        </Flex>
      </View>
    </Card>
  );
}

function isStateOfRequest({
  state,
  requestId,
}: {
  state: QrSignInRequestState | null;
  requestId: number;
}): boolean {
  return (
    (state?.status === "pending" || state?.status === "claimed") &&
    state.requestId === requestId
  );
}

function QrSignInRequest({
  state,
  onStartNewRequest,
  onApprove,
  onDeny,
}: {
  state: QrSignInRequestState;
  onStartNewRequest: () => void;
  onApprove: (approval: {
    requestId: number;
    confirmationCode: string;
  }) => Promise<void>;
  onDeny: (requestId: number) => void;
}) {
  switch (state.status) {
    case "creating":
      return (
        <View padding="size-400">
          <Loading />
        </View>
      );
    case "pending":
      return (
        <QrCode
          key={state.signInUrl}
          signInUrl={state.signInUrl}
          displaySeconds={state.displaySeconds}
        />
      );
    case "claimed":
      return (
        <ApprovalForm
          claimantUserAgent={state.claimantUserAgent}
          claimantIpAddress={state.claimantIpAddress}
          onApprove={(confirmationCode) =>
            onApprove({ requestId: state.requestId, confirmationCode })
          }
          onDeny={() => onDeny(state.requestId)}
        />
      );
    case "approved":
      return (
        <>
          <View padding="size-200">
            <Alert variant="success" title="Sign-in approved">
              Your other device is now signed in to this account.
            </Alert>
          </View>
          <DialogFooter>
            <Button slot="close" size="S">
              Done
            </Button>
          </DialogFooter>
        </>
      );
    case "expired":
    case "failed":
      return (
        <>
          <View padding="size-200">
            {state.status === "expired" ? (
              <Alert variant="warning" title="Sign-in request expired">
                The request was not completed in time. Show a new code to try
                again.
              </Alert>
            ) : (
              <Alert variant="danger" title="Sign-in not completed">
                {state.message}
              </Alert>
            )}
          </View>
          <DialogFooter>
            <Button slot="close" size="S">
              Close
            </Button>
            <Button variant="primary" size="S" onPress={onStartNewRequest}>
              Show a new code
            </Button>
          </DialogFooter>
        </>
      );
    default:
      return assertUnreachable(state);
  }
}

const qrCodeCSS = css`
  /* A QR code needs dark modules on a light background in every theme. */
  background-color: white;
  padding: var(--global-dimension-size-200);
  border-radius: var(--global-rounding-medium);
  line-height: 0;
`;

const emptyRing = keyframes`
  to {
    stroke-dashoffset: 100;
  }
`;

/**
 * A ring that empties one time over --countdown-ring-seconds. The values
 * match the small ProgressCircle.
 */
const countdownRingCSS = css`
  flex: none;
  width: 18px;
  height: 18px;
  /* Start the arc at the top of the ring. */
  transform: rotate(-90deg);
  circle {
    fill: none;
    stroke-width: 2px;
  }
  .countdown-ring__track {
    stroke: var(--global-color-gray-300);
  }
  .countdown-ring__arc {
    stroke: var(--global-color-primary);
    stroke-dasharray: 100;
    animation: ${emptyRing} calc(var(--countdown-ring-seconds) * 1s) linear
      forwards;
  }
  @media (prefers-reduced-motion: reduce) {
    .countdown-ring__arc {
      animation: none;
    }
  }
`;

/**
 * Shows one code with a ring that empties over the time the code is on
 * display. Mount it with the code as its key so the ring restarts with each
 * new code.
 */
function QrCode({
  signInUrl,
  displaySeconds,
}: {
  signInUrl: string;
  displaySeconds: number;
}) {
  const isLoopbackAddress = LOOPBACK_HOSTNAMES.includes(
    window.location.hostname
  );
  return (
    <View padding="size-200">
      <Flex direction="column" gap="size-200" alignItems="center">
        {isLoopbackAddress && (
          <Alert
            variant="warning"
            title="This address works on this computer only"
          >
            Another device cannot open {window.location.host}. Open Phoenix at
            an address that your other device can reach, then show the code
            again.
          </Alert>
        )}
        <div css={qrCodeCSS}>
          <QRCodeSVG
            value={signInUrl}
            size={220}
            level="M"
            title="QR code to sign in on another device"
          />
        </div>
        <Flex direction="row" gap="size-150" alignItems="center">
          {/* The text beside the ring gives the same information. */}
          <svg
            aria-hidden
            viewBox="0 0 18 18"
            css={countdownRingCSS}
            style={
              { "--countdown-ring-seconds": displaySeconds } as CSSProperties
            }
          >
            <circle className="countdown-ring__track" cx="9" cy="9" r="7" />
            <circle
              className="countdown-ring__arc"
              cx="9"
              cy="9"
              r="7"
              pathLength="100"
            />
          </svg>
          <Text color="text-700" size="S">
            Scan this code with the camera of your other device. The code works
            one time and changes every {displaySeconds} seconds.
          </Text>
        </Flex>
      </Flex>
    </View>
  );
}

function ApprovalForm({
  claimantUserAgent,
  claimantIpAddress,
  onApprove,
  onDeny,
}: {
  claimantUserAgent: string | null;
  claimantIpAddress: string | null;
  onApprove: (confirmationCode: string) => Promise<void>;
  onDeny: () => void;
}) {
  const {
    control,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<ApprovalFormParams>({ defaultValues: { confirmationCode: "" } });
  return (
    <Form
      onSubmit={handleSubmit(({ confirmationCode }) =>
        onApprove(confirmationCode)
      )}
    >
      <View padding="size-200">
        <Flex direction="column" gap="size-200">
          <Text>
            A device scanned the code and now shows a two-digit number. Approve
            the sign-in only if that device is yours.
          </Text>
          <Flex direction="column" gap="size-50">
            <Text color="text-700" size="S">
              Device: {claimantUserAgent ?? "unknown"}
            </Text>
            <Text color="text-700" size="S">
              IP address: {claimantIpAddress ?? "unknown"}
            </Text>
          </Flex>
          <Controller
            name="confirmationCode"
            control={control}
            rules={{
              required: "Enter the number that the other device shows",
              pattern: {
                value: /^\d{2}$/,
                message: "The number has two digits",
              },
            }}
            render={({
              field: { name, onChange, onBlur, value },
              fieldState: { invalid, error },
            }) => (
              <TextField
                isRequired
                autoFocus
                name={name}
                value={value}
                isInvalid={invalid}
                onChange={onChange}
                onBlur={onBlur}
                inputMode="numeric"
                maxLength={2}
                size="S"
              >
                <Label>Number shown on the other device</Label>
                <Input autoComplete="off" />
                {error && <FieldError>{error.message}</FieldError>}
              </TextField>
            )}
          />
        </Flex>
      </View>
      <DialogFooter>
        <Button size="S" onPress={onDeny} isDisabled={isSubmitting}>
          Deny
        </Button>
        <Button
          variant="primary"
          size="S"
          type="submit"
          isDisabled={isSubmitting}
        >
          Approve sign-in
        </Button>
      </DialogFooter>
    </Form>
  );
}
