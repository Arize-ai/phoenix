import { useEffect, useRef, useState } from "react";

import { Alert, Button, Flex, Heading, Text, View } from "@phoenix/components";
import { useFunctionality } from "@phoenix/contexts/FunctionalityContext";
import { useInterval } from "@phoenix/hooks";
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

type ClaimResponse = { confirmation_code: string };

const DISABLED_MESSAGE =
  "Sign-in with a QR code is turned off on this Phoenix server.";
const INVALID_CODE_MESSAGE =
  "This QR code is no longer valid. Show a new code on your other device and scan it again.";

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
  const [state, setState] = useState<QrSignInState>(() => {
    if (window.Config.qrSignInDisabled) {
      return { status: "failed", message: DISABLED_MESSAGE };
    }
    return code && authenticationEnabled
      ? { status: "ready" }
      : { status: "failed", message: INVALID_CODE_MESSAGE };
  });

  useEffect(() => {
    if (window.location.hash) {
      window.history.replaceState(
        window.history.state,
        "",
        window.location.pathname + window.location.search
      );
    }
  }, []);

  // Only one redeem request runs at a time. The server signs in the first
  // one, so a second request in flight would report the request as gone.
  const isRedeemingRef = useRef(false);
  const redeemRequest = async () => {
    const response = await fetch(prependBasename("/auth/qr-sign-in/redeem"), {
      method: "POST",
    });
    if (response.status === 204) {
      // The page stays on screen until the browser has loaded the app. This
      // state stops the poll, which the server would now answer with 404.
      setState({ status: "signedIn" });
      window.location.assign(prependBasename("/"));
    } else if (response.status === 404) {
      setState({
        status: "failed",
        message:
          "The sign-in request was denied or has expired. Show a new code on your other device and scan it again.",
      });
    }
    // Any other response is "not approved yet" or a temporary server or
    // network problem, so the next interval tries again.
  };
  useInterval(
    () => {
      if (isRedeemingRef.current) {
        return;
      }
      isRedeemingRef.current = true;
      redeemRequest()
        // A failed poll is retried on the next interval.
        .catch(() => {})
        .finally(() => {
          isRedeemingRef.current = false;
        });
    },
    state.status === "awaitingApproval" ? POLL_INTERVAL_MS : null
  );

  const claimRequest = async () => {
    setState({ status: "claiming" });
    const sendClaim = () =>
      fetch(prependBasename("/auth/qr-sign-in/claim"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code }),
      });
    try {
      // A mobile browser can fail this request without sending it, when the
      // connection it reuses was closed while the page waited for the tap.
      // The second attempt opens a new connection.
      const response = await sendClaim().catch(sendClaim);
      if (!response.ok) {
        setState({
          status: "failed",
          message:
            response.status === 429
              ? "Too many attempts. Wait a minute, then scan a new code."
              : INVALID_CODE_MESSAGE,
        });
        return;
      }
      const { confirmation_code } = (await response.json()) as ClaimResponse;
      setState({
        status: "awaitingApproval",
        confirmationCode: confirmation_code,
      });
    } catch {
      setState({
        status: "failed",
        message: "Phoenix could not start the sign-in. Scan the code again.",
      });
    }
  };

  return (
    <AuthLayout>
      <Flex direction="column" gap="size-200" alignItems="center">
        <View paddingBottom="size-200">
          <PhoenixLogo />
        </View>
        {state.status === "failed" ? (
          <Alert variant="danger" title="Sign-in not completed">
            {state.message}
          </Alert>
        ) : state.status === "awaitingApproval" ? (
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
        ) : state.status === "signedIn" ? (
          <Heading level={1}>This device is signed in</Heading>
        ) : (
          <>
            <Heading level={1}>Sign in to Phoenix on this device</Heading>
            <Text color="text-700">
              You scanned a sign-in code. Continue only if you showed the code
              from your own Phoenix account.
            </Text>
            <Button
              variant="primary"
              isDisabled={state.status === "claiming"}
              onPress={() => {
                void claimRequest();
              }}
            >
              Continue
            </Button>
          </>
        )}
      </Flex>
    </AuthLayout>
  );
}
