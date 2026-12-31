import { css } from "@emotion/react";
import { useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { graphql, useFragment } from "react-relay";

import {
  Alert,
  Button,
  FieldError,
  Flex,
  GridList,
  GridListItem,
  Input,
  Label,
  SearchField,
  Text,
  TextField,
  View,
} from "@phoenix/components";
import { SearchIcon } from "@phoenix/components/core/field";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { isStringArray } from "@phoenix/typeUtils";

import type { UserGroupForm_users$key } from "./__generated__/UserGroupForm_users.graphql";

export type UserGroupFormParams = {
  displayName: string;
  memberIds: string[];
};

const memberListCSS = css`
  height: 240px;
  overflow-y: auto;
  border: 1px solid var(--global-border-color-default);
  border-radius: var(--global-rounding-small);
`;

const memberLabelCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
`;

function useCandidateMembers(query: UserGroupForm_users$key) {
  const data = useFragment<UserGroupForm_users$key>(
    graphql`
      fragment UserGroupForm_users on Query {
        users(first: 1000) {
          edges {
            node {
              id
              username
              email
              profilePictureUrl
              role {
                name
              }
            }
          }
        }
      }
    `,
    query
  );
  return useMemo(
    () =>
      data.users.edges
        .map(({ node }) => node)
        .filter((user) => user.role.name !== "SYSTEM"),
    [data.users]
  );
}

export function UserGroupForm({
  query,
  defaultValues,
  submitLabel,
  isSubmitting,
  errorMessage,
  onSubmit,
  onCancel,
}: {
  query: UserGroupForm_users$key;
  defaultValues: UserGroupFormParams;
  submitLabel: string;
  isSubmitting: boolean;
  errorMessage: string | null;
  onSubmit: (params: UserGroupFormParams) => void;
  onCancel: () => void;
}) {
  const candidateMembers = useCandidateMembers(query);
  const [memberSearch, setMemberSearch] = useState("");
  const visibleMembers = useMemo(() => {
    const normalizedSearch = memberSearch.trim().toLowerCase();
    if (!normalizedSearch) {
      return candidateMembers;
    }
    return candidateMembers.filter(
      (user) =>
        user.username.toLowerCase().includes(normalizedSearch) ||
        (user.email ?? "").toLowerCase().includes(normalizedSearch)
    );
  }, [candidateMembers, memberSearch]);
  const { control, handleSubmit } = useForm<UserGroupFormParams>({
    defaultValues,
  });
  return (
    <form onSubmit={handleSubmit(onSubmit)}>
      {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}
      <View padding="size-200">
        <Flex direction="column" gap="size-200">
          <Controller
            control={control}
            name="displayName"
            rules={{
              validate: (value) =>
                value.trim().length > 0 || "Name is required",
            }}
            render={({ field, fieldState: { invalid, error } }) => (
              <TextField {...field} size="S" isInvalid={invalid} autoFocus>
                <Label>Name</Label>
                <Input />
                {error && <FieldError>{error.message}</FieldError>}
              </TextField>
            )}
          />
          <Controller
            control={control}
            name="memberIds"
            render={({ field }) => (
              <Flex direction="column" gap="size-50">
                <Text size="S" weight="heavy">
                  {`Members (${field.value.length})`}
                </Text>
                <SearchField
                  size="S"
                  aria-label="Search users"
                  value={memberSearch}
                  onChange={setMemberSearch}
                >
                  <SearchIcon />
                  <Input placeholder="Search users" />
                </SearchField>
                <div css={memberListCSS}>
                  <GridList
                    aria-label="Members"
                    selectionMode="multiple"
                    selectionBehavior="toggle"
                    items={visibleMembers}
                    selectedKeys={field.value}
                    onSelectionChange={(keys) => {
                      if (keys === "all") {
                        return;
                      }
                      const visibleIds = new Set(
                        visibleMembers.map((user) => user.id)
                      );
                      const selectedVisibleIds = Array.from(keys);
                      if (!isStringArray(selectedVisibleIds)) {
                        return;
                      }
                      field.onChange([
                        ...field.value.filter((id) => !visibleIds.has(id)),
                        ...selectedVisibleIds,
                      ]);
                    }}
                    renderEmptyState={() => (
                      <View padding="size-200">
                        <Text size="S" color="text-700">
                          No users found
                        </Text>
                      </View>
                    )}
                  >
                    {(user) => (
                      <GridListItem
                        id={user.id}
                        textValue={user.username}
                        subtitle={
                          <Text size="XS" color="text-700">
                            {user.email}
                          </Text>
                        }
                      >
                        <span css={memberLabelCSS}>
                          <UserPicture
                            name={user.username}
                            profilePictureUrl={user.profilePictureUrl ?? null}
                            size={18}
                          />
                          <Text size="S">{user.username}</Text>
                        </span>
                      </GridListItem>
                    )}
                  </GridList>
                </div>
              </Flex>
            )}
          />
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
          <Button size="S" onPress={onCancel} isDisabled={isSubmitting}>
            Cancel
          </Button>
          <Button
            size="S"
            variant="primary"
            type="submit"
            isDisabled={isSubmitting}
          >
            {submitLabel}
          </Button>
        </Flex>
      </View>
    </form>
  );
}
