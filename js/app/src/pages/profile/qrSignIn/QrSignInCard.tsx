import {
  Alert,
  Button,
  Card,
  Dialog,
  DialogTrigger,
  Flex,
  Loading,
  Modal,
  ModalOverlay,
  Text,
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

import { QrCode } from "./QrCode";
import { QrSignInApprovalForm } from "./QrSignInApprovalForm";
import type { QrSignInRequestState } from "./useQrSignInRequest";
import { useQrSignInRequest } from "./useQrSignInRequest";

/**
 * Lets the signed-in user sign in another device. The dialog shows a QR code
 * for the other device to scan, then asks the user to approve that device.
 * The sign-in request exists only while the dialog is open.
 */
export function QrSignInCard() {
  const { state, startNewRequest, cancelRequest, approveRequest, denyRequest } =
    useQrSignInRequest();

  const handleDialogOpenChange = (isOpen: boolean) => {
    if (isOpen) {
      startNewRequest();
    } else {
      cancelRequest();
    }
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
            onOpenChange={handleDialogOpenChange}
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
                        onStartNewRequest={startNewRequest}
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

/**
 * The dialog content for each state of the sign-in request.
 */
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
          key={state.code}
          code={state.code}
          displaySeconds={state.displaySeconds}
        />
      );
    case "claimed":
      return (
        <QrSignInApprovalForm
          claimantUserAgent={state.claimantUserAgent}
          claimantIpAddress={state.claimantIpAddress}
          claimantClientName={state.claimantClientName}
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
