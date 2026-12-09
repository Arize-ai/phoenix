import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import {
  Button,
  Flex,
  Icon,
  Icons,
  Loading,
  Text,
  Tooltip,
  TooltipTrigger,
  View,
} from "@phoenix/components";
import { AsidePanel } from "@phoenix/components/react-resizable-panels";

import type { DatasetVersionsAsideQuery } from "./__generated__/DatasetVersionsAsideQuery.graphql";
import { DatasetVersionsTimeline } from "./DatasetVersionsTimeline";

const asideCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
`;

/**
 * The dataset's version history beside the examples table. Render it as the
 * last child of the table's horizontal resizable `Group`.
 */
type DatasetVersionsAsideOpenProps = {
  isOpen: boolean;
  onIsOpenChange: (isOpen: boolean) => void;
};

export function DatasetVersionsAsidePanel({
  datasetId,
  isOpen,
  onIsOpenChange,
}: DatasetVersionsAsideOpenProps & { datasetId: string }) {
  const onClose = () => onIsOpenChange(false);
  return (
    <AsidePanel
      isOpen={isOpen}
      onIsOpenChange={onIsOpenChange}
      fallback={
        <DatasetVersionsAsideFrame onClose={onClose}>
          <Loading />
        </DatasetVersionsAsideFrame>
      }
    >
      <DatasetVersionsAsideContent datasetId={datasetId} onClose={onClose} />
    </AsidePanel>
  );
}

function DatasetVersionsAsideFrame({
  onClose,
  children,
}: {
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <section css={asideCSS} aria-label="Versions">
      <View
        flex="none"
        paddingStart="size-200"
        paddingEnd="size-100"
        paddingY="size-100"
        borderBottomColor="default"
        borderBottomWidth="thin"
      >
        <Flex justifyContent="space-between" alignItems="center">
          <Text elementType="h2" weight="heavy">
            Versions
          </Text>
          <TooltipTrigger>
            <Button
              size="S"
              variant="quiet"
              aria-label="Close versions"
              leadingVisual={<Icon svg={<Icons.Close />} />}
              onPress={onClose}
            />
            <Tooltip offset={1}>Close versions</Tooltip>
          </TooltipTrigger>
        </Flex>
      </View>
      {children}
    </section>
  );
}

function DatasetVersionsAsideContent({
  datasetId,
  onClose,
}: {
  datasetId: string;
  onClose: () => void;
}) {
  const data = useLazyLoadQuery<DatasetVersionsAsideQuery>(
    graphql`
      query DatasetVersionsAsideQuery($datasetId: ID!) {
        dataset: node(id: $datasetId) {
          ... on Dataset {
            ...DatasetVersionsTimeline_versions
          }
        }
      }
    `,
    { datasetId }
  );
  return (
    <DatasetVersionsAsideFrame onClose={onClose}>
      <DatasetVersionsTimeline dataset={data.dataset} />
    </DatasetVersionsAsideFrame>
  );
}

export function DatasetVersionsAsideToggleButton({
  isOpen,
  onIsOpenChange,
}: DatasetVersionsAsideOpenProps) {
  return (
    <Button
      size="M"
      aria-expanded={isOpen}
      onPress={() => onIsOpenChange(!isOpen)}
    >
      Versions
    </Button>
  );
}
