import { css, keyframes } from "@emotion/react";
import { QRCodeSVG } from "qrcode.react";
import type { CSSProperties } from "react";

import { Alert, Flex, Text, View } from "@phoenix/components";
import { prependBasename } from "@phoenix/utils/routingUtils";

const LOOPBACK_HOSTNAMES = ["localhost", "127.0.0.1", "[::1]"];

/**
 * The code travels in the URL fragment, which browsers do not send to the
 * server, so it stays out of access logs and Referer headers.
 */
function createSignInUrl(code: string): string {
  return `${window.location.origin}${prependBasename("/qr-sign-in")}#${code}`;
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
export function QrCode({
  code,
  displaySeconds,
}: {
  code: string;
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
            value={createSignInUrl(code)}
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
