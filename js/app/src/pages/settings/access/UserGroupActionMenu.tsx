import { css } from "@emotion/react";
import { useState } from "react";

import {
  Button,
  Icon,
  Icons,
  Menu,
  MenuItem,
  MenuTrigger,
  Popover,
} from "@phoenix/components";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import { assertUnreachable } from "@phoenix/typeUtils";

import { formatGroupProvider } from "./accessPolicyUtils";
import { DeleteUserGroupDialog, EditUserGroupDialog } from "./UserGroupDialogs";
import { isLocalUserGroup } from "./userGroupUtils";

const compactMenuCSS = css`
  --menu-min-width: auto;
`;

const USER_GROUP_ACTIONS = ["edit", "delete"] as const;

type UserGroupAction = (typeof USER_GROUP_ACTIONS)[number];

function isUserGroupAction(value: unknown): value is UserGroupAction {
  return (USER_GROUP_ACTIONS as readonly unknown[]).includes(value);
}

export function UserGroupActionMenu({
  userGroupId,
  displayName,
  provider,
  accessPolicyCount,
}: {
  userGroupId: string;
  displayName: string;
  provider: string;
  accessPolicyCount: number;
}) {
  const [openAction, setOpenAction] = useState<UserGroupAction | null>(null);
  const isLocal = isLocalUserGroup(provider);
  const closeDialog = () => setOpenAction(null);
  return (
    <StopPropagation>
      <MenuTrigger>
        <Button
          size="S"
          aria-label="Group actions"
          leadingVisual={<Icon svg={<Icons.MoreHorizontal />} />}
        />
        <Popover placement="bottom end">
          <Menu
            aria-label="Group actions"
            css={compactMenuCSS}
            disabledKeys={isLocal ? [] : USER_GROUP_ACTIONS}
            onAction={(action) => {
              if (isUserGroupAction(action)) {
                setOpenAction(action);
              }
            }}
          >
            <MenuItem id="edit" leadingContent={<Icon svg={<Icons.Edit />} />}>
              Edit
            </MenuItem>
            <MenuItem
              id="delete"
              leadingContent={<Icon svg={<Icons.Trash />} />}
            >
              Delete
            </MenuItem>
          </Menu>
          {!isLocal && (
            <p css={syncedNoteCSS}>
              {`Managed in ${formatGroupProvider(provider)}`}
            </p>
          )}
        </Popover>
      </MenuTrigger>
      {openAction != null && (
        <UserGroupActionDialog
          action={openAction}
          userGroupId={userGroupId}
          displayName={displayName}
          accessPolicyCount={accessPolicyCount}
          onClose={closeDialog}
        />
      )}
    </StopPropagation>
  );
}

function UserGroupActionDialog({
  action,
  userGroupId,
  displayName,
  accessPolicyCount,
  onClose,
}: {
  action: UserGroupAction;
  userGroupId: string;
  displayName: string;
  accessPolicyCount: number;
  onClose: () => void;
}) {
  switch (action) {
    case "edit":
      return (
        <EditUserGroupDialog userGroupId={userGroupId} onClose={onClose} />
      );
    case "delete":
      return (
        <DeleteUserGroupDialog
          userGroupId={userGroupId}
          displayName={displayName}
          accessPolicyCount={accessPolicyCount}
          onClose={onClose}
        />
      );
    default:
      return assertUnreachable(action);
  }
}

const syncedNoteCSS = css`
  margin: 0;
  padding: var(--global-dimension-size-50) var(--global-dimension-size-150)
    var(--global-dimension-size-100);
  font-size: var(--global-font-size-xs);
  color: var(--global-text-color-700);
`;
