import { useState } from "react";
import { graphql, useMutation } from "react-relay";
import { useNavigate } from "react-router";

import {
  Alert,
  Button,
  Dialog,
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
  Flex,
  Icon,
  Icons,
  Menu,
  MenuItem,
  MenuTrigger,
  Modal,
  ModalOverlay,
  Popover,
  Text,
  View,
} from "@phoenix/components";
import { useNotifySuccess } from "@phoenix/contexts";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { AutomationActionMenuDeleteMutation } from "./__generated__/AutomationActionMenuDeleteMutation.graphql";

const AutomationAction = {
  Edit: "edit",
  Delete: "delete",
} as const;

/**
 * The secondary actions of an automation: edit it or delete it.
 */
export function AutomationActionMenu({
  automationId,
  automationName,
  connectionIds = [],
  onAutomationDeleted,
}: {
  automationId: string;
  automationName: string;
  /** The automation lists to remove the automation from when it is deleted. */
  connectionIds?: string[];
  onAutomationDeleted?: () => void;
}) {
  const navigate = useNavigate();
  const notifySuccess = useNotifySuccess();
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [commitDelete, isDeleting] =
    useMutation<AutomationActionMenuDeleteMutation>(graphql`
      mutation AutomationActionMenuDeleteMutation(
        $input: DeleteAutomationInput!
        $connections: [ID!]!
      ) {
        deleteAutomation(input: $input) {
          deletedAutomationId @deleteEdge(connections: $connections)
        }
      }
    `);
  return (
    <>
      <MenuTrigger>
        <Button
          size="S"
          aria-label={`Actions for ${automationName}`}
          leadingVisual={<Icon svg={<Icons.MoreHorizontal />} />}
        />
        <Popover>
          <Menu
            onAction={(action) => {
              if (action === AutomationAction.Edit) {
                navigate(`/automations/${automationId}/edit`);
              } else if (action === AutomationAction.Delete) {
                setError(null);
                setIsDeleteDialogOpen(true);
              }
            }}
          >
            <MenuItem id={AutomationAction.Edit} textValue="Edit automation">
              <Flex gap="size-75" alignItems="center">
                <Icon svg={<Icons.Edit />} />
                <Text>Edit</Text>
              </Flex>
            </MenuItem>
            <MenuItem
              id={AutomationAction.Delete}
              textValue="Delete automation"
            >
              <Flex gap="size-75" alignItems="center">
                <Icon svg={<Icons.Trash />} />
                <Text>Delete</Text>
              </Flex>
            </MenuItem>
          </Menu>
        </Popover>
      </MenuTrigger>
      <ModalOverlay
        isOpen={isDeleteDialogOpen}
        onOpenChange={setIsDeleteDialogOpen}
      >
        <Modal size="S">
          <Dialog>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Delete automation</DialogTitle>
                <DialogTitleExtra>
                  <DialogCloseButton slot="close" />
                </DialogTitleExtra>
              </DialogHeader>
              {error ? <Alert variant="danger">{error}</Alert> : null}
              <View padding="size-200">
                <Text>
                  Delete <strong>{automationName}</strong> and its run history?
                  The chats of past runs stay in the owner&apos;s chat history.
                </Text>
              </View>
              <View
                paddingEnd="size-200"
                paddingTop="size-100"
                paddingBottom="size-100"
                borderTopColor="default"
                borderTopWidth="thin"
              >
                <Flex direction="row" justifyContent="end" gap="size-100">
                  <Button
                    size="S"
                    onPress={() => setIsDeleteDialogOpen(false)}
                    isDisabled={isDeleting}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="S"
                    variant="danger"
                    isDisabled={isDeleting}
                    onPress={() => {
                      setError(null);
                      commitDelete({
                        variables: {
                          input: { id: automationId },
                          connections: connectionIds,
                        },
                        onCompleted: () => {
                          setIsDeleteDialogOpen(false);
                          notifySuccess({
                            title: "Automation deleted",
                            message: `${automationName} has been deleted.`,
                          });
                          onAutomationDeleted?.();
                        },
                        onError: (mutationError) => {
                          setError(
                            getErrorMessagesFromRelayMutationError(
                              mutationError
                            )?.[0] ?? mutationError.message
                          );
                        },
                      });
                    }}
                  >
                    {isDeleting ? "Deleting..." : "Delete automation"}
                  </Button>
                </Flex>
              </View>
            </DialogContent>
          </Dialog>
        </Modal>
      </ModalOverlay>
    </>
  );
}
