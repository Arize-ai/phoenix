import {
  Icon,
  Icons,
  Menu,
  MenuButton,
  MenuButtonValue,
  MenuItem,
  MenuTrigger,
  Popover,
  SelectChevronUpDownIcon,
  Text,
} from "@phoenix/components";

const NEW_POLICY_KEY = "new-policy";

export type RetentionPolicyOption = {
  id: string;
  name: string;
  /** A summary of the policy's rule, e.g. "30 days" or "Infinite". */
  ruleText: string;
};

/**
 * A menu that shows a project's retention policy and assigns another one,
 * or starts a new policy for the project.
 */
export function ProjectRetentionPolicyMenu({
  projectName,
  selectedPolicyId,
  selectedPolicyName,
  policies,
  onSelectPolicy,
  onNewPolicy,
}: {
  projectName: string;
  selectedPolicyId: string;
  selectedPolicyName: string;
  policies: readonly RetentionPolicyOption[];
  /** Called with the id of a policy other than the selected one. */
  onSelectPolicy: (policyId: string) => void;
  onNewPolicy: () => void;
}) {
  return (
    <MenuTrigger>
      <MenuButton
        size="S"
        aria-label={`Retention policy for ${projectName}: ${selectedPolicyName}`}
        trailingVisual={<SelectChevronUpDownIcon />}
      >
        <MenuButtonValue>{selectedPolicyName}</MenuButtonValue>
      </MenuButton>
      <Popover placement="bottom start">
        <Menu
          aria-label={`Assign a retention policy to ${projectName}`}
          selectionMode="single"
          selectedKeys={[selectedPolicyId]}
          onAction={(key) => {
            if (key === NEW_POLICY_KEY) {
              onNewPolicy();
            } else if (key !== selectedPolicyId) {
              onSelectPolicy(String(key));
            }
          }}
        >
          {policies.map((policy) => (
            <MenuItem
              key={policy.id}
              id={policy.id}
              textValue={policy.name}
              trailingContent={<Text color="text-700">{policy.ruleText}</Text>}
            >
              {policy.name}
            </MenuItem>
          ))}
          <MenuItem
            id={NEW_POLICY_KEY}
            textValue="New policy"
            leadingContent={<Icon svg={<Icons.Plus />} />}
          >
            New policy
          </MenuItem>
        </Menu>
      </Popover>
    </MenuTrigger>
  );
}
