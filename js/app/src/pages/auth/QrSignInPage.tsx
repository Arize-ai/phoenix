import { useEffect, useRef, useState } from "react";

import { Alert, Button, Flex, Heading, Text, View } from "@phoenix/components";
import { useFunctionality } from "@phoenix/contexts/FunctionalityContext";
import { useInterval } from "@phoenix/hooks";
import { assertUnreachable } from "@phoenix/typeUtils";
import { prependBasename } from "@phoenix/utils/routingUtils";

import { AuthLayout } from "./AuthLayout";
import { PhoenixLogo } from "./PhoenixLogo";

const POLL_INTERVAL_MS = 2000;

type QrSignInState =
  | { status: "ready" }
  | { status: "claiming" }
  | { status: "awaitingApproval"; confirmationCode: string }
  | { status: "signedIn" }
  | { status: "failed"; message: string };

type ClaimResult =
  | { status: "claimed"; confirmationCode: string }
  | { status: "invalidCode" }
  | { status: "rateLimited" };

type RedeemResult = "signedIn" | "waiting" | "gone";

const DISABLED_MESSAGE =
  "Sign-in with a QR code is turned off on this Phoenix server.";
const INVALID_CODE_MESSAGE =
  "This QR code is no longer valid. Show a new code on your other device and scan it again.";
const RATE_LIMITED_MESSAGE =
  "Too many attempts. Wait a minute, then scan a new code.";
const CLAIM_NOT_SENT_MESSAGE =
  "Phoenix could not start the sign-in. Scan the code again.";
const REQUEST_GONE_MESSAGE =
  "The sign-in request was denied or has expired. Show a new code on your other device and scan it again.";

function sendClaim(code: string): Promise<Response> {
  return fetch(prependBasename("/auth/qr-sign-in/claim"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
}

async function claimQrSignInRequest(code: string): Promise<ClaimResult> {
  // A mobile browser can fail this request without sending it, when the
  // connection it reuses was closed while the page waited for the tap. The
  // second attempt opens a new connection.
  const response = await sendClaim(code).catch(() => sendClaim(code));
  if (response.status === 429) {
    return { status: "rateLimited" };
  }
  if (!response.ok) {
    return { status: "invalidCode" };
  }
  const { confirmation_code } = (await response.json()) as {
    confirmation_code: string;
  };
  return { status: "claimed", confirmationCode: confirmation_code };
}

async function redeemQrSignInRequest(): Promise<RedeemResult> {
  const response = await fetch(prependBasename("/auth/qr-sign-in/redeem"), {
    method: "POST",
  });
  if (response.status === 204) {
    return "signedIn";
  }
  // Any response other than "not found" is "not approved yet" or a temporary
  // server problem.
  return response.status === 404 ? "gone" : "waiting";
}

function removeCodeFromAddressBar() {
  if (window.location.hash) {
    window.history.replaceState(
      window.history.state,
      "",
      window.location.pathname + window.location.search
    );
  }
}

/**
 * The page a device opens when it scans a QR code from a signed-in device.
 * It claims the sign-in request, shows the number the user must enter on the
 * signed-in device, and waits for the approval that signs this device in.
 */
export function QrSignInPage() {
  const { authenticationEnabled } = useFunctionality();
  // The code arrives in the URL fragment. It is read once and then removed
  // from the address bar so it does not stay in the browser history.
  const [code] = useState(() => window.location.hash.slice(1));
  useEffect(removeCodeFromAddressBar, []);

  const [state, setState] = useState<QrSignInState>(() => {
    if (window.Config.qrSignInDisabled) {
      return { status: "failed", message: DISABLED_MESSAGE };
    }
    if (!code || !authenticationEnabled) {
      return { status: "failed", message: INVALID_CODE_MESSAGE };
    }
    return { status: "ready" };
  });

  const claimRequest = async () => {
    setState({ status: "claiming" });
    try {
      const claimResult = await claimQrSignInRequest(code);
      switch (claimResult.status) {
        case "claimed":
          setState({
            status: "awaitingApproval",
            confirmationCode: claimResult.confirmationCode,
          });
          break;
        case "rateLimited":
          setState({ status: "failed", message: RATE_LIMITED_MESSAGE });
          break;
        case "invalidCode":
          setState({ status: "failed", message: INVALID_CODE_MESSAGE });
          break;
        default:
          assertUnreachable(claimResult);
      }
    } catch {
      setState({ status: "failed", message: CLAIM_NOT_SENT_MESSAGE });
    }
  };
  const handleContinue = () => {
    void claimRequest();
  };

  // Only one redeem request runs at a time. The server signs in the first
  // one, so a second request in flight would report the request as gone.
  const isRedeemingRef = useRef(false);
  const redeemRequest = async () => {
    if (isRedeemingRef.current) {
      return;
    }
    isRedeemingRef.current = true;
    try {
      const redeemResult = await redeemQrSignInRequest();
      if (redeemResult === "signedIn") {
        // The page stays on screen until the browser has loaded the app. This
        // state stops the poll, which the server would now answer with 404.
        setState({ status: "signedIn" });
        window.location.assign(prependBasename("/"));
      } else if (redeemResult === "gone") {
        setState({ status: "failed", message: REQUEST_GONE_MESSAGE });
      }
    } catch {
      // A failed poll is retried on the next interval.
    } finally {
      isRedeemingRef.current = false;
    }
  };
  const pollForApproval = () => {
    void redeemRequest();
  };
  useInterval(
    pollForApproval,
    state.status === "awaitingApproval" ? POLL_INTERVAL_MS : null
  );

  return (
    <AuthLayout>
      <Flex direction="column" gap="size-200" alignItems="center">
        <View paddingBottom="size-200">
          <PhoenixLogo />
        </View>
        <QrSignInStep state={state} onContinue={handleContinue} />
      </Flex>
    </AuthLayout>
  );
}

/**
 * The page content for each step of the sign-in on the scanning device.
 */
function QrSignInStep({
  state,
  onContinue,
}: {
  state: QrSignInState;
  onContinue: () => void;
}) {
  switch (state.status) {
    case "ready":
    case "claiming":
      return (
        <>
          <Heading level={1}>Sign in to Phoenix on this device</Heading>
          <Text color="text-700">
            You scanned a sign-in code. Continue only if you showed the code
            from your own Phoenix account.
          </Text>
          <Button
            variant="primary"
            isDisabled={state.status === "claiming"}
            onPress={onContinue}
          >
            Continue
          </Button>
        </>
      );
    case "awaitingApproval":
      return (
        <>
          <Heading level={1}>Enter this number on your other device</Heading>
          <Text
            size="XXL"
            weight="heavy"
            fontFamily="mono"
            data-testid="qr-sign-in-confirmation-code"
          >
            {state.confirmationCode}
          </Text>
          <Text color="text-700">
            This device signs in after you approve it on the device that shows
            the QR code.
          </Text>
        </>
      );
    case "signedIn":
      return <Heading level={1}>This device is signed in</Heading>;
    case "failed":
      return (
        <Alert variant="danger" title="Sign-in not completed">
          {state.message}
        </Alert>
      );
    default:
      return assertUnreachable(state);
  }
}
