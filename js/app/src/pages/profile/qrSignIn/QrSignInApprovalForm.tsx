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
  claimantClientName,
  onApprove,
  onDeny,
}: {
  claimantUserAgent: string | null;
  claimantIpAddress: string | null;
  /** The name of the application that scanned the code, or null for a browser */
  claimantClientName: string | null;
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
          {claimantClientName != null && (
            <Alert variant="info" title="An application asks for access">
              The application reports its name as "{claimantClientName}". After
              you approve it, it can use Phoenix with your account, and it stays
              signed in after you log out of this browser. You can remove it on
              the Apps tab of your profile.
            </Alert>
          )}
          <Flex direction="column" gap="size-50">
            {claimantClientName != null && (
              <Text color="text-700" size="S">
                Application: {claimantClientName}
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
