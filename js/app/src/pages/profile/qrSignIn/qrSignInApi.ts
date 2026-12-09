import { authFetch } from "@phoenix/authFetch";
import { prependBasename } from "@phoenix/utils/routingUtils";

const REQUESTS_PATH = "/auth/qr-sign-in/requests";

export type CreatedQrSignInRequest = {
  requestId: number;
  code: string;
  /** How long to show the code before replacing it with a new one */
  displaySeconds: number;
};

export type ReplacedQrSignInCode = {
  code: string;
  displaySeconds: number;
};

export type QrSignInClaimantClient = {
  /** The name that the application registered for itself */
  name: string;
  /** Whether the Phoenix deployment registered the application itself */
  isFirstParty: boolean;
  /** How long the application stays signed in after approval */
  grantDays: number;
};

export type QrSignInRequestStatus =
  | { status: "pending" }
  | {
      status: "claimed";
      claimantUserAgent: string | null;
      claimantIpAddress: string | null;
      /** The application that scanned the code, or null for a browser */
      claimantClient: QrSignInClaimantClient | null;
    }
  | { status: "approved" }
  /** The request expired or was cancelled */
  | { status: "gone" };

function requestPath(requestId: number): string {
  return prependBasename(`${REQUESTS_PATH}/${requestId}`);
}

export async function createQrSignInRequest(): Promise<CreatedQrSignInRequest> {
  const response = await authFetch(prependBasename(REQUESTS_PATH), {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error("Failed to create the sign-in request");
  }
  const { id, code, display_seconds } = (await response.json()) as {
    id: number;
    code: string;
    display_seconds: number;
  };
  return { requestId: id, code, displaySeconds: display_seconds };
}

export async function fetchQrSignInRequestStatus(
  requestId: number
): Promise<QrSignInRequestStatus> {
  const response = await authFetch(requestPath(requestId));
  if (response.status === 404) {
    return { status: "gone" };
  }
  if (!response.ok) {
    throw new Error("Failed to fetch the sign-in request");
  }
  const { status, claimant_user_agent, claimant_ip_address, claimant_client } =
    (await response.json()) as {
      status: "pending" | "claimed" | "approved";
      claimant_user_agent: string | null;
      claimant_ip_address: string | null;
      claimant_client: {
        name: string;
        is_first_party: boolean;
        grant_days: number;
      } | null;
    };
  return status === "claimed"
    ? {
        status,
        claimantUserAgent: claimant_user_agent,
        claimantIpAddress: claimant_ip_address,
        claimantClient:
          claimant_client != null
            ? {
                name: claimant_client.name,
                isFirstParty: claimant_client.is_first_party,
                grantDays: claimant_client.grant_days,
              }
            : null,
      }
    : { status };
}

/**
 * Replaces the code of a request that no device has scanned yet. Returns null
 * when the request was claimed or is gone, so that it can show no new code.
 * Throws when the replacement fails for another reason, such as a server that
 * cannot be reached for a moment.
 */
export async function replaceQrSignInCode(
  requestId: number
): Promise<ReplacedQrSignInCode | null> {
  const response = await authFetch(`${requestPath(requestId)}/code`, {
    method: "POST",
  });
  if (response.status === 409) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`Phoenix could not replace the code (${response.status}).`);
  }
  const { code, display_seconds } = (await response.json()) as {
    code: string;
    display_seconds: number;
  };
  return { code, displaySeconds: display_seconds };
}

/**
 * Returns whether the request is approved. The server cancels the request
 * when the confirmation code is wrong.
 */
export async function approveQrSignInRequest({
  requestId,
  confirmationCode,
}: {
  requestId: number;
  confirmationCode: string;
}): Promise<boolean> {
  const response = await authFetch(`${requestPath(requestId)}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirmation_code: confirmationCode }),
  });
  // 409 means the request was already approved, for example from another tab
  // that shows the same dialog.
  return response.ok || response.status === 409;
}

export function deleteQrSignInRequest(requestId: number): void {
  // A request that is not deleted expires on the server.
  authFetch(requestPath(requestId), { method: "DELETE" }).catch(() => {});
}
