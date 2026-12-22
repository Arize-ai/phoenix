import { css } from "@emotion/react";
import { graphql, usePaginationFragment } from "react-relay";

import { Text, Timeline, TimelineItem } from "@phoenix/components";
import { EmptyState, EmptyStateGraphic } from "@phoenix/components/core/empty";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { useCurrentTime, useTimeFormatters } from "@phoenix/hooks";

import type { DatasetVersionsTimeline_versions$key } from "./__generated__/DatasetVersionsTimeline_versions.graphql";

const PAGE_SIZE = 50;

const scrollCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  box-sizing: border-box;
  overflow: auto;
  /* The reserved scrollbar gutter supplies most of the end padding */
  scrollbar-gutter: stable;
  padding: var(--global-dimension-size-100);
  padding-inline-end: var(--global-dimension-size-50);
`;

/**
 * The version ID and when it was created on one line. The ID takes the
 * remaining space and is the first to truncate.
 */
const itemHeaderCSS = css`
  display: flex;
  align-items: baseline;
  gap: var(--global-dimension-size-100);
  min-width: 0;
  white-space: nowrap;
  .dataset-version-item__id {
    flex: 1 1 0;
    min-width: 0;
  }
`;

type DatasetVersionsTimelineProps = {
  dataset: DatasetVersionsTimeline_versions$key;
};

/**
 * Scrollable timeline of a dataset's versions, newest first
 */
export function DatasetVersionsTimeline({
  dataset,
}: DatasetVersionsTimelineProps) {
  const { nowEpochMs } = useCurrentTime();
  const { relativeTimeFormatter } = useTimeFormatters();
  const { data, loadNext, hasNext, isLoadingNext } = usePaginationFragment(
    graphql`
      fragment DatasetVersionsTimeline_versions on Dataset
      @refetchable(queryName: "DatasetVersionsTimelinePaginationQuery")
      @argumentDefinitions(
        after: { type: "String", defaultValue: null }
        first: { type: "Int", defaultValue: 50 }
      ) {
        versions(
          first: $first
          after: $after
          sort: { col: createdAt, dir: desc }
        ) @connection(key: "DatasetVersionsTimeline_versions", filters: []) {
          edges {
            version: node {
              id
              description
              createdAt
            }
          }
        }
      }
    `,
    dataset
  );
  const fetchMoreOnBottomReached = (scrollContainer: HTMLDivElement) => {
    const { scrollHeight, scrollTop, clientHeight } = scrollContainer;
    if (
      scrollHeight - scrollTop - clientHeight < 300 &&
      !isLoadingNext &&
      hasNext
    ) {
      loadNext(PAGE_SIZE);
    }
  };
  if (data.versions.edges.length === 0) {
    return (
      <EmptyState
        graphic={<EmptyStateGraphic variant="version" />}
        description="No versions yet"
      />
    );
  }
  return (
    <div
      css={scrollCSS}
      onScroll={(event) => fetchMoreOnBottomReached(event.currentTarget)}
    >
      <Timeline isTruncated={hasNext}>
        {data.versions.edges.map(({ version }) => (
          <TimelineItem key={version.id}>
            <div css={itemHeaderCSS}>
              <span className="dataset-version-item__id">
                <Truncate maxWidth="100%" title={version.id}>
                  <Text fontFamily="mono" size="XS">
                    {version.id}
                  </Text>
                </Truncate>
              </span>
              <Text color="text-700" size="XS">
                {relativeTimeFormatter({
                  date: new Date(version.createdAt),
                  baseDate: new Date(nowEpochMs),
                })}
              </Text>
            </div>
            {version.description ? (
              <Truncate maxWidth="100%" title={version.description}>
                <Text color="text-700" size="XS">
                  {version.description}
                </Text>
              </Truncate>
            ) : null}
          </TimelineItem>
        ))}
      </Timeline>
    </div>
  );
}
