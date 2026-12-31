import type { ReactNode } from "react";

import { Flex, Text, View } from "@phoenix/components";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { UserPicture } from "@phoenix/components/user/UserPicture";
import { useCurrentTime, useTimeFormatters } from "@phoenix/hooks";

type VersionSummaryProps = {
  id: string;
  sequenceNumber: number;
  description?: string | null;
  createdAt: string;
  user?: {
    username: string;
    profilePictureUrl?: string | null;
  } | null;
  /** The version's tags, rendered as tokens. */
  tags?: ReactNode;
};

/**
 * One row of a version list: the sequence number and id, then the
 * description, tags, author and age. Shared by prompt and decision versions.
 */
export function VersionSummary({
  id,
  sequenceNumber,
  description,
  createdAt,
  user,
  tags,
}: VersionSummaryProps) {
  const { nowEpochMs } = useCurrentTime();
  const { relativeTimeFormatter } = useTimeFormatters();
  return (
    <Flex direction="column" gap="size-50">
      <View width="100%">
        <Flex
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          width="100%"
        >
          <Flex
            direction="row"
            gap="size-100"
            alignItems="baseline"
            minWidth={0}
          >
            <Text fontFamily="mono" size="XS">
              {`v${sequenceNumber}`}
            </Text>
            <Truncate maxWidth="100%" title={id}>
              <Text color="text-500" size="XS">
                {id}
              </Text>
            </Truncate>
          </Flex>
        </Flex>
      </View>
      <View data-testid="version-item-description" paddingStart="size-400">
        <Flex direction="column" gap="size-100">
          <Truncate maxWidth={"100%"}>
            <Text color="text-700" size="XS">
              {description || "No Description"}
            </Text>
          </Truncate>
          <Flex
            justifyContent="space-between"
            alignItems="center"
            gap="size-100"
          >
            <Flex direction="row" gap="size-50" alignItems="center" wrap="wrap">
              {tags}
            </Flex>
            <Flex
              direction="row"
              gap="size-100"
              alignItems="center"
              flex="none"
            >
              {user && (
                <Flex direction="row" gap="size-50" alignItems="center">
                  <UserPicture
                    size={14}
                    name={user.username}
                    profilePictureUrl={user.profilePictureUrl}
                  />
                  <Text size="XS">{user.username}</Text>
                </Flex>
              )}
              <Text color="text-300" size="XS">
                {relativeTimeFormatter({
                  date: new Date(createdAt),
                  baseDate: new Date(nowEpochMs),
                })}
              </Text>
            </Flex>
          </Flex>
        </Flex>
      </View>
    </Flex>
  );
}
