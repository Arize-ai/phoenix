import { Suspense, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import {
  ConnectionHandler,
  graphql,
  useLazyLoadQuery,
  useMutation,
} from "react-relay";

import {
  Alert,
  Button,
  ComboBox,
  ComboBoxItem,
  Dialog,
  DialogCloseButton,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTitleExtra,
  DialogTrigger,
  FieldError,
  Flex,
  Form,
  Icon,
  Icons,
  Input,
  Label,
  ListBox,
  Loading,
  Popover,
  Radio,
  RadioGroup,
  Select,
  SelectChevronUpDownIcon,
  SelectItem,
  SelectValue,
  Text,
  TextArea,
  TextField,
  View,
  ViewportModal,
  ViewportModalOverlay,
} from "@phoenix/components";
import { normalizeUserRole } from "@phoenix/constants";
import { useNotifySuccess } from "@phoenix/contexts";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

import type { NewAccessPolicyDialogMutation } from "./__generated__/NewAccessPolicyDialogMutation.graphql";
import type { NewAccessPolicyDialogOptionsQuery } from "./__generated__/NewAccessPolicyDialogOptionsQuery.graphql";
import { ACCESS_POLICIES_CONNECTION_KEY } from "./AccessPoliciesTable";
import type { AccessPolicyFormValues } from "./accessPolicyFormUtils";
import {
  DEFAULT_ACCESS_POLICY_FORM_VALUES,
  isAccessPolicyResourceScope,
  isAccessPolicySubjectKind,
  toCreateAccessPolicyInput,
} from "./accessPolicyFormUtils";

export function NewAccessPolicyButton() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <DialogTrigger isOpen={isOpen} onOpenChange={setIsOpen}>
      <Button
        size="S"
        variant="primary"
        leadingVisual={<Icon svg={<Icons.Plus />} />}
      >
        New Policy
      </Button>
      <ViewportModalOverlay>
        <ViewportModal size="M">
          <Dialog>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>New Access Policy</DialogTitle>
                <DialogTitleExtra>
                  <DialogCloseButton slot="close" />
                </DialogTitleExtra>
              </DialogHeader>
              <Suspense fallback={<Loading />}>
                <NewAccessPolicyForm
                  onAccessPolicyCreated={() => setIsOpen(false)}
                />
              </Suspense>
            </DialogContent>
          </Dialog>
        </ViewportModal>
      </ViewportModalOverlay>
    </DialogTrigger>
  );
}

function NewAccessPolicyForm({
  onAccessPolicyCreated,
}: {
  onAccessPolicyCreated: () => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const notifySuccess = useNotifySuccess();
  const options = useLazyLoadQuery<NewAccessPolicyDialogOptionsQuery>(
    graphql`
      query NewAccessPolicyDialogOptionsQuery {
        permissionSets(first: 1000) {
          edges {
            node {
              id
              name
              permissions
            }
          }
        }
        userRoles {
          id
          name
        }
        users(first: 1000) {
          edges {
            node {
              id
              username
              email
            }
          }
        }
        projects(first: 1000) {
          edges {
            node {
              id
              name
            }
          }
        }
      }
    `,
    {},
    { fetchPolicy: "store-and-network" }
  );
  const [commit, isCommitting] = useMutation<NewAccessPolicyDialogMutation>(
    graphql`
      mutation NewAccessPolicyDialogMutation(
        $input: CreateAccessPolicyInput!
        $connections: [ID!]!
      ) {
        createAccessPolicy(input: $input) {
          node
            @appendNode(
              connections: $connections
              edgeTypeName: "AccessPolicyEdge"
            ) {
            ...AccessPoliciesTable_accessPolicy
          }
        }
      }
    `
  );
  const { control, handleSubmit } = useForm<AccessPolicyFormValues>({
    defaultValues: DEFAULT_ACCESS_POLICY_FORM_VALUES,
  });
  const subjectKind = useWatch({ control, name: "subjectKind" });
  const resourceScope = useWatch({ control, name: "resourceScope" });

  const permissionSets = options.permissionSets.edges.map((edge) => edge.node);
  const users = options.users.edges.map((edge) => edge.node);
  const projects = options.projects.edges.map((edge) => edge.node);

  const onSubmit = (values: AccessPolicyFormValues) => {
    setError(null);
    commit({
      variables: {
        input: toCreateAccessPolicyInput(values),
        connections: [
          ConnectionHandler.getConnectionID(
            "client:root",
            ACCESS_POLICIES_CONNECTION_KEY
          ),
        ],
      },
      onCompleted: () => {
        notifySuccess({
          title: "Access policy created",
          message: "The policy now applies to the people it names.",
        });
        onAccessPolicyCreated();
      },
      onError: (mutationError) => {
        setError(
          getErrorMessagesFromRelayMutationError(mutationError)?.join("\n") ??
            mutationError.message
        );
      },
    });
  };

  return (
    <Form onSubmit={handleSubmit(onSubmit)}>
      {error && (
        <View paddingX="size-200" paddingTop="size-100">
          <Alert variant="danger" banner>
            {error}
          </Alert>
        </View>
      )}
      <View padding="size-200">
        <Flex direction="column" gap="size-200">
          <Controller
            name="subjectKind"
            control={control}
            render={({ field }) => (
              <RadioGroup
                direction="column"
                value={field.value}
                onChange={(value) => {
                  if (isAccessPolicySubjectKind(value)) {
                    field.onChange(value);
                  }
                }}
              >
                <Label>Who gets access</Label>
                <Radio value="role">Everyone with a role</Radio>
                <Radio value="user">One user</Radio>
                <Radio value="everyone">Everyone</Radio>
              </RadioGroup>
            )}
          />
          {subjectKind === "role" && (
            <Controller
              name="userRoleId"
              control={control}
              rules={{ required: "Choose a role" }}
              render={({ field, fieldState }) => (
                <Select
                  value={field.value || null}
                  onChange={(key) => field.onChange(String(key))}
                  onBlur={field.onBlur}
                  isInvalid={fieldState.invalid}
                  isRequired
                  placeholder="Choose a role"
                >
                  <Label>Role</Label>
                  <Button>
                    <SelectValue />
                    <SelectChevronUpDownIcon />
                  </Button>
                  <Popover>
                    <ListBox>
                      {options.userRoles.map((userRole) => (
                        <SelectItem key={userRole.id} id={userRole.id}>
                          {normalizeUserRole(userRole.name)}
                        </SelectItem>
                      ))}
                    </ListBox>
                  </Popover>
                  <FieldError>{fieldState.error?.message}</FieldError>
                </Select>
              )}
            />
          )}
          {subjectKind === "user" && (
            <Controller
              name="userId"
              control={control}
              rules={{ required: "Choose a user" }}
              render={({ field, fieldState }) => (
                <ComboBox
                  label="User"
                  placeholder="Search users"
                  size="L"
                  isRequired
                  selectedKey={field.value || null}
                  onSelectionChange={(key) => field.onChange(key ?? "")}
                  onBlur={field.onBlur}
                  isInvalid={fieldState.invalid}
                  errorMessage={fieldState.error?.message}
                  menuTrigger="focus"
                >
                  {users.map((user) => (
                    <ComboBoxItem
                      key={user.id}
                      id={user.id}
                      textValue={user.username}
                    >
                      {user.username}
                    </ComboBoxItem>
                  ))}
                </ComboBox>
              )}
            />
          )}
          <Controller
            name="permissionSetId"
            control={control}
            rules={{ required: "Choose an access level" }}
            render={({ field, fieldState }) => (
              <Select
                value={field.value || null}
                onChange={(key) => field.onChange(String(key))}
                onBlur={field.onBlur}
                isInvalid={fieldState.invalid}
                isRequired
                placeholder="Choose an access level"
              >
                <Label>Access level</Label>
                <Button>
                  <SelectValue />
                  <SelectChevronUpDownIcon />
                </Button>
                <Popover>
                  <ListBox>
                    {permissionSets.map((permissionSet) => (
                      <SelectItem
                        key={permissionSet.id}
                        id={permissionSet.id}
                        textValue={permissionSet.name}
                      >
                        {permissionSet.name}
                      </SelectItem>
                    ))}
                  </ListBox>
                </Popover>
                {fieldState.error ? (
                  <FieldError>{fieldState.error.message}</FieldError>
                ) : (
                  <Text slot="description">
                    The permission set the policy grants.
                  </Text>
                )}
              </Select>
            )}
          />
          <Controller
            name="resourceScope"
            control={control}
            render={({ field }) => (
              <RadioGroup
                direction="column"
                value={field.value}
                onChange={(value) => {
                  if (isAccessPolicyResourceScope(value)) {
                    field.onChange(value);
                  }
                }}
              >
                <Label>Projects</Label>
                <Radio value="allProjects">All projects</Radio>
                <Radio value="oneProject">One project</Radio>
              </RadioGroup>
            )}
          />
          {resourceScope === "oneProject" && (
            <Controller
              name="projectId"
              control={control}
              rules={{ required: "Choose a project" }}
              render={({ field, fieldState }) => (
                <ComboBox
                  label="Project"
                  placeholder="Search projects"
                  size="L"
                  isRequired
                  selectedKey={field.value || null}
                  onSelectionChange={(key) => field.onChange(key ?? "")}
                  onBlur={field.onBlur}
                  isInvalid={fieldState.invalid}
                  errorMessage={fieldState.error?.message}
                  menuTrigger="focus"
                >
                  {projects.map((project) => (
                    <ComboBoxItem
                      key={project.id}
                      id={project.id}
                      textValue={project.name}
                    >
                      {project.name}
                    </ComboBoxItem>
                  ))}
                </ComboBox>
              )}
            />
          )}
          <Controller
            name="name"
            control={control}
            render={({ field }) => (
              <TextField
                name={field.name}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
              >
                <Label>Name</Label>
                <Input />
                <Text slot="description">
                  Optional. Must be unique among policies.
                </Text>
              </TextField>
            )}
          />
          <Controller
            name="description"
            control={control}
            render={({ field }) => (
              <TextField
                name={field.name}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
              >
                <Label>Description</Label>
                <TextArea />
                <Text slot="description">
                  Optional. Why this access exists.
                </Text>
              </TextField>
            )}
          />
        </Flex>
      </View>
      <DialogFooter>
        <Button variant="default" slot="close">
          Cancel
        </Button>
        <Button variant="primary" type="submit" isDisabled={isCommitting}>
          {isCommitting ? "Creating..." : "Create Policy"}
        </Button>
      </DialogFooter>
    </Form>
  );
}
