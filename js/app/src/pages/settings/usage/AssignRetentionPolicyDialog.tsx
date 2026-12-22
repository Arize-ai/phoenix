import {
  Button,
  Dialog,
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
  Flex,
  Text,
  View,
} from "@phoenix/components";
import { useTimeFormatters } from "@phoenix/hooks/useTimeFormatters";

/**
 * Confirms assigning a retention policy that can delete traces the project
 * holds now. Render it inside a modal overlay.
 */
export function AssignRetentionPolicyDialog({
  projectName,
  policyName,
  policyRuleText,
  oldestTraceStartTime,
  onAssign,
}: {
  projectName: string;
  policyName: string;
  /** A summary of the policy's rule, e.g. "30 days". */
  policyRuleText: string;
  /** When the project's oldest trace started. */
  oldestTraceStartTime: Date;
  onAssign: () => void;
}) {
  const { dateFormatter } = useTimeFormatters();
  return (
    <Dialog>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{`Assign ${policyName} to ${projectName}`}</DialogTitle>
          <DialogTitleExtra>
            <DialogCloseButton slot="close" />
          </DialogTitleExtra>
        </DialogHeader>
        <View padding="size-200">
          <Flex direction="column" gap="size-100">
            <Text>{`${policyName} keeps ${policyRuleText}.`}</Text>
            <Text color="text-700">
              {`${projectName} has traces back to ${dateFormatter(oldestTraceStartTime)}. Traces outside the rule are deleted the next time the policy runs, and this cannot be undone.`}
            </Text>
          </Flex>
        </View>
        <View
          paddingEnd="size-200"
          paddingTop="size-100"
          paddingBottom="size-100"
          borderTopColor="default"
          borderTopWidth="thin"
        >
          <Flex direction="row" justifyContent="end" gap="size-100">
            <Button variant="default" size="S" slot="close">
              Cancel
            </Button>
            <Button variant="danger" size="S" onPress={onAssign}>
              Assign policy
            </Button>
          </Flex>
        </View>
      </DialogContent>
    </Dialog>
  );
}
