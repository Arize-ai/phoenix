import { Controller, useForm } from "react-hook-form";

import {
  Alert,
  Button,
  FieldError,
  Flex,
  Form,
  Input,
  Label,
  Text,
  TextField,
  View,
} from "@phoenix/components";
import { DialogFooter } from "@phoenix/components/core/dialog";

import type { QrSignInClaimantClient } from "./qrSignInApi";

type ApprovalFormParams = {
  confirmationCode: string;
};

/**
 * Asks the user for the number that the scanning device shows, to approve or
 * deny its sign-in.
 */
export function QrSignInApprovalForm({
  claimantUserAgent,
  claimantIpAddress,
  claimantClient,
  onApprove,
  onDeny,
}: {
  claimantUserAgent: string | null;
  claimantIpAddress: string | null;
  /** The application that scanned the code, or null for a browser */
  claimantClient: QrSignInClaimantClient | null;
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
          {claimantClient != null && (
            <ApplicationAccessNotice claimantClient={claimantClient} />
          )}
          <Flex direction="column" gap="size-50">
            {claimantClient != null && (
              <Text color="text-700" size="S">
                Application: {claimantClient.name}
              </Text>
            )}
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

/**
 * Tells the user what an application receives when they approve it. Any
 * application can register itself under any name, so the notice presents the
 * name of an application that the deployment did not register as a claim.
 */
function ApplicationAccessNotice({
  claimantClient,
}: {
  claimantClient: QrSignInClaimantClient;
}) {
  const { name, isFirstParty, grantDays } = claimantClient;
  const accessDescription = `After you approve it, it can use Phoenix with your account for up to ${grantDays} days, and it stays signed in after you log out of this browser. You can remove it on the Apps tab of your profile.`;
  if (isFirstParty) {
    return (
      <Alert variant="info" title="An application asks for access">
        The application is "{name}". {accessDescription}
      </Alert>
    );
  }
  return (
    <Alert variant="warning" title="An unverified application asks for access">
      The application reports its name as "{name}". Phoenix cannot confirm that
      name. {accessDescription}
    </Alert>
  );
}
