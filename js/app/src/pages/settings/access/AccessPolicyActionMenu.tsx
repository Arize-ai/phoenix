import {
  Button,
  Flex,
  Icon,
  Icons,
  Menu,
  MenuItem,
  MenuTrigger,
  Popover,
} from "@phoenix/components";
import { StopPropagation } from "@phoenix/components/StopPropagation";
import { assertUnreachable } from "@phoenix/typeUtils";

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
        <Popover>
          <Menu
            aria-label="Policy actions"
            onAction={(action) => {
              if (isAccessPolicyAction(action)) {
                runAccessPolicyAction(action);
              }
            }}
          >
            <MenuItem id="edit">
              <Flex direction="row" gap="size-75" alignItems="center">
                <Icon svg={<Icons.Edit />} />
                Edit
              </Flex>
            </MenuItem>
            <MenuItem id="delete">
              <Flex direction="row" gap="size-75" alignItems="center">
                <Icon svg={<Icons.Trash />} />
                Delete
              </Flex>
            </MenuItem>
          </Menu>
        </Popover>
      </MenuTrigger>
    </StopPropagation>
  );
}
