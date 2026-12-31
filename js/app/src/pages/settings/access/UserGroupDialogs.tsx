import { type ReactNode, Suspense, useState } from "react";
import {
  ConnectionHandler,
  graphql,
  useLazyLoadQuery,
  useMutation,
} from "react-relay";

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
  Loading,
  Modal,
  ModalOverlay,
  Text,
  View,
} from "@phoenix/components";
import { useNotifySuccess } from "@phoenix/contexts";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { UserGroupDialogsCreateMutation } from "./__generated__/UserGroupDialogsCreateMutation.graphql";
import type { UserGroupDialogsDeleteMutation } from "./__generated__/UserGroupDialogsDeleteMutation.graphql";
import type { UserGroupDialogsEditQuery } from "./__generated__/UserGroupDialogsEditQuery.graphql";
import type { UserGroupDialogsNewQuery } from "./__generated__/UserGroupDialogsNewQuery.graphql";
import type { UserGroupDialogsPatchMutation } from "./__generated__/UserGroupDialogsPatchMutation.graphql";
import { formatCount } from "./accessPolicyUtils";
import { type UserGroupFormParams, UserGroupForm } from "./UserGroupForm";
import { getUserGroupMemberChanges } from "./userGroupUtils";

const USER_GROUPS_CONNECTION_KEY = "SettingsAccessGroupsPage_userGroups";

function getUserGroupsConnectionId(): string {
  return ConnectionHandler.getConnectionID(
    "client:root",
    USER_GROUPS_CONNECTION_KEY
  );
}

function toErrorMessage(error: Error): string {
  return getErrorMessagesFromRelayMutationError(error)?.[0] ?? error.message;
}

function UserGroupModal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <ModalOverlay
      isOpen
      isDismissable
      onOpenChange={(isOpen) => {
        if (!isOpen) {
          onClose();
        }
      }}
    >
      <Modal size="M">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{title}</DialogTitle>
              <DialogTitleExtra>
                <DialogCloseButton slot="close" />
              </DialogTitleExtra>
            </DialogHeader>
            <Suspense fallback={<Loading />}>{children}</Suspense>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}

function NewUserGroupForm({ onClose }: { onClose: () => void }) {
  const data = useLazyLoadQuery<UserGroupDialogsNewQuery>(
    graphql`
      query UserGroupDialogsNewQuery {
        ...UserGroupForm_users
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  const notifySuccess = useNotifySuccess();
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [commit, isCommitting] = useMutation<UserGroupDialogsCreateMutation>(
    graphql`
      mutation UserGroupDialogsCreateMutation(
        $input: CreateUserGroupInput!
        $connections: [ID!]!
      ) {
        createUserGroup(input: $input) {
          node
            @appendNode(
              connections: $connections
              edgeTypeName: "UserGroupEdge"
            ) {
            displayName
            ...SettingsAccessGroupsPage_userGroup
          }
        }
      }
    `
  );
  return (
    <UserGroupForm
      query={data}
      defaultValues={{ displayName: "", memberIds: [] }}
      submitLabel="Create group"
      isSubmitting={isCommitting}
      errorMessage={errorMessage}
      onCancel={onClose}
      onSubmit={({ displayName, memberIds }: UserGroupFormParams) => {
        commit({
          variables: {
            input: { displayName, memberIds },
            connections: [getUserGroupsConnectionId()],
          },
          onCompleted: (response) => {
            notifySuccess({
              title: "Group created",
              message: `Group "${response.createUserGroup.node.displayName}" was created.`,
            });
            onClose();
          },
          onError: (error) => setErrorMessage(toErrorMessage(error)),
        });
      }}
    />
  );
}

export function NewUserGroupButton() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <Button
        size="S"
        variant="primary"
        leadingVisual={<Icon svg={<Icons.Plus />} />}
        onPress={() => setIsOpen(true)}
      >
        Add Group
      </Button>
      {isOpen && (
        <UserGroupModal title="New group" onClose={() => setIsOpen(false)}>
          <NewUserGroupForm onClose={() => setIsOpen(false)} />
        </UserGroupModal>
      )}
    </>
  );
}

function EditUserGroupForm({
  userGroupId,
  onClose,
}: {
  userGroupId: string;
  onClose: () => void;
}) {
  const data = useLazyLoadQuery<UserGroupDialogsEditQuery>(
    graphql`
      query UserGroupDialogsEditQuery($userGroupId: ID!) {
        ...UserGroupForm_users
        userGroup: node(id: $userGroupId) {
          ... on UserGroup {
            displayName
            groupKey
            members(first: 1000) {
              edges {
                node {
                  id
                }
              }
            }
          }
        }
      }
    `,
    { userGroupId },
    { fetchPolicy: "network-only" }
  );
  const notifySuccess = useNotifySuccess();
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [commit, isCommitting] = useMutation<UserGroupDialogsPatchMutation>(
    graphql`
      mutation UserGroupDialogsPatchMutation($input: PatchUserGroupInput!) {
        patchUserGroup(input: $input) {
          node {
            displayName
            ...SettingsAccessGroupsPage_userGroup
          }
        }
      }
    `
  );
  const initialDisplayName =
    data.userGroup.displayName ?? data.userGroup.groupKey ?? "";
  const initialMemberIds =
    data.userGroup.members?.edges.map(({ node }) => node.id) ?? [];
  return (
    <UserGroupForm
      query={data}
      defaultValues={{
        displayName: initialDisplayName,
        memberIds: initialMemberIds,
      }}
      submitLabel="Save changes"
      isSubmitting={isCommitting}
      errorMessage={errorMessage}
      onCancel={onClose}
      onSubmit={({ displayName, memberIds }: UserGroupFormParams) => {
        const { addMemberIds, removeMemberIds } = getUserGroupMemberChanges({
          initialMemberIds,
          memberIds,
        });
        commit({
          variables: {
            input: {
              id: userGroupId,
              displayName:
                displayName.trim() === initialDisplayName
                  ? undefined
                  : displayName,
              addMemberIds,
              removeMemberIds,
            },
          },
          onCompleted: (response) => {
            notifySuccess({
              title: "Group updated",
              message: `Group "${response.patchUserGroup.node.displayName}" was updated.`,
            });
            onClose();
          },
          onError: (error) => setErrorMessage(toErrorMessage(error)),
        });
      }}
    />
  );
}

export function EditUserGroupDialog({
  userGroupId,
  onClose,
}: {
  userGroupId: string;
  onClose: () => void;
}) {
  return (
    <UserGroupModal title="Edit group" onClose={onClose}>
      <EditUserGroupForm userGroupId={userGroupId} onClose={onClose} />
    </UserGroupModal>
  );
}

export function DeleteUserGroupDialog({
  userGroupId,
  displayName,
  accessPolicyCount,
  onClose,
}: {
  userGroupId: string;
  displayName: string;
  accessPolicyCount: number;
  onClose: () => void;
}) {
  const notifySuccess = useNotifySuccess();
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [commit, isCommitting] = useMutation<UserGroupDialogsDeleteMutation>(
    graphql`
      mutation UserGroupDialogsDeleteMutation(
        $input: DeleteUserGroupInput!
        $connections: [ID!]!
      ) {
        deleteUserGroup(input: $input) {
          id @deleteEdge(connections: $connections)
        }
      }
    `
  );
  return (
    <ModalOverlay
      isOpen
      isDismissable
      onOpenChange={(isOpen) => {
        if (!isOpen) {
          onClose();
        }
      }}
    >
      <Modal size="S">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Delete group</DialogTitle>
              <DialogTitleExtra>
                <DialogCloseButton slot="close" />
              </DialogTitleExtra>
            </DialogHeader>
            {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}
            <View padding="size-200">
              <Flex direction="column" gap="size-100">
                <Text color="danger">
                  {`Are you sure you want to delete the group "${displayName}"? This cannot be undone.`}
                </Text>
                {accessPolicyCount > 0 && (
                  <Text color="danger">
                    {`${formatCount({
                      count: accessPolicyCount,
                      singular: "policy",
                      plural: "policies",
                    })} for this group will also be deleted, and its members lose the access they grant.`}
                  </Text>
                )}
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
                <Button size="S" onPress={onClose} isDisabled={isCommitting}>
                  Cancel
                </Button>
                <Button
                  size="S"
                  variant="danger"
                  isDisabled={isCommitting}
                  onPress={() => {
                    commit({
                      variables: {
                        input: { id: userGroupId },
                        connections: [getUserGroupsConnectionId()],
                      },
                      onCompleted: () => {
                        notifySuccess({
                          title: "Group deleted",
                          message: `Group "${displayName}" was deleted.`,
                        });
                        onClose();
                      },
                      onError: (error) =>
                        setErrorMessage(toErrorMessage(error)),
                    });
                  }}
                >
                  Delete group
                </Button>
              </Flex>
            </View>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}
