import { css } from "@emotion/react";
import { QRCodeSVG } from "qrcode.react";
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
  ProgressCircle,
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
          <DialogTrigger>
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
                    <QrSignInRequest />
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

/**
 * Creates a sign-in request when it mounts and cancels it when it unmounts,
 * so a code is valid only while its dialog is open.
 */
function QrSignInRequest() {
  const [state, setState] = useState<QrSignInRequestState>({
    status: "creating",
  });
  const [numRequestsStarted, setNumRequestsStarted] = useState(1);
  // The request to cancel when the dialog closes. An approved request is left
  // in place: the other device still has to redeem it.
  const cancellableRequestIdRef = useRef<number | null>(null);

  useEffect(() => {
    let isCancelled = false;
    const createRequest = async () => {
      try {
        const response = await authFetch(prependBasename(REQUESTS_PATH), {
          method: "POST",
        });
        if (!response.ok) {
          throw new Error("Failed to create the sign-in request");
        }
        const { id, code, display_seconds } =
          (await response.json()) as CreatedRequest;
        if (isCancelled) {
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
        if (!isCancelled) {
          setState({
            status: "failed",
            message: "Phoenix could not create a QR code.",
          });
        }
      }
    };
    void createRequest();
    return () => {
      isCancelled = true;
      const requestId = cancellableRequestIdRef.current;
      if (requestId != null) {
        cancellableRequestIdRef.current = null;
        void authFetch(requestPath(requestId), { method: "DELETE" });
      }
    };
  }, [numRequestsStarted]);

  const activeRequestId =
    state.status === "pending" || state.status === "claimed"
      ? state.requestId
      : null;
  useEffect(() => {
    if (activeRequestId == null) {
      return undefined;
    }
    let isCancelled = false;
    const pollRequest = async () => {
      const response = await authFetch(requestPath(activeRequestId));
      if (isCancelled) {
        return;
      }
      if (response.status === 404) {
        cancellableRequestIdRef.current = null;
        setState({ status: "expired" });
        return;
      }
      if (!response.ok) {
        return;
      }
      const requestStatus = (await response.json()) as RequestStatus;
      if (requestStatus.status === "claimed") {
        setState((currentState) =>
          currentState.status === "pending"
            ? {
                status: "claimed",
                requestId: activeRequestId,
                claimantUserAgent: requestStatus.claimant_user_agent,
                claimantIpAddress: requestStatus.claimant_ip_address,
              }
            : currentState
        );
      }
    };
    const intervalId = window.setInterval(() => {
      // A failed poll is retried on the next interval.
      pollRequest().catch(() => {});
    }, POLL_INTERVAL_MS);
    return () => {
      isCancelled = true;
      window.clearInterval(intervalId);
    };
  }, [activeRequestId]);

  const pendingState = state.status === "pending" ? state : null;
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
        currentState.status === "pending" &&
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

  const startNewRequest = () => {
    setState({ status: "creating" });
    setNumRequestsStarted((numRequests) => numRequests + 1);
  };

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
    try {
      const response = await authFetch(`${requestPath(requestId)}/approve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmation_code: confirmationCode }),
      });
      // 409 means the request was already approved, for example from
      // another tab that shows the same dialog.
      setState(
        response.ok || response.status === 409
          ? { status: "approved" }
          : {
              status: "failed",
              message:
                "The number did not match or the request expired. The other device was not signed in.",
            }
      );
    } catch {
      setState({
        status: "failed",
        message: "Phoenix could not approve the sign-in request.",
      });
    }
  };

  const denyRequest = (requestId: number) => {
    cancellableRequestIdRef.current = null;
    void authFetch(requestPath(requestId), { method: "DELETE" });
    setState({
      status: "failed",
      message: "You denied the request. The other device was not signed in.",
    });
  };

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
            approveRequest({ requestId: state.requestId, confirmationCode })
          }
          onDeny={() => denyRequest(state.requestId)}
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
            <Button variant="primary" size="S" onPress={startNewRequest}>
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
  const [secondsRemaining, setSecondsRemaining] = useState(displaySeconds);
  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setSecondsRemaining((seconds) => Math.max(seconds - 1, 0));
    }, 1000);
    return () => {
      window.clearInterval(intervalId);
    };
  }, []);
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
          <ProgressCircle
            size="S"
            aria-label="Time until the code changes"
            value={(secondsRemaining / displaySeconds) * 100}
          />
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
