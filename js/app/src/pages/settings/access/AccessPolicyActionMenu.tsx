import { css } from "@emotion/react";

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

const compactMenuCSS = css`
  --menu-min-width: auto;
`;

const ACCESS_POLICY_ACTIONS = ["edit", "delete"] as const;

type AccessPolicyAction = (typeof ACCESS_POLICY_ACTIONS)[number];

function isAccessPolicyAction(value: unknown): value is AccessPolicyAction {
  return (ACCESS_POLICY_ACTIONS as readonly unknown[]).includes(value);
}

function runAccessPolicyAction(action: AccessPolicyAction) {
  switch (action) {
    case "edit":
      window.alert("TODO: implement editing access policies.");
      return;
    case "delete":
      window.alert("TODO: implement deleting access policies.");
      return;
    default:
      assertUnreachable(action);
  }
}

export function AccessPolicyActionMenu() {
  return (
    <StopPropagation>
      <MenuTrigger>
        <Button
          size="S"
          aria-label="Policy actions"
          leadingVisual={<Icon svg={<Icons.MoreHorizontal />} />}
        />
        <Popover placement="bottom end">
          <Menu
            aria-label="Policy actions"
            css={compactMenuCSS}
            onAction={(action) => {
              if (isAccessPolicyAction(action)) {
                runAccessPolicyAction(action);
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
        </Popover>
      </MenuTrigger>
    </StopPropagation>
  );
}
