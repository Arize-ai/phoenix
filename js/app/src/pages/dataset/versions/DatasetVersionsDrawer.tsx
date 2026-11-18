import { Suspense } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { Dialog, Drawer, Flex, Loading } from "@phoenix/components";
import {
  DialogCloseButton,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@phoenix/components/core/dialog";
import {
  DRAWER_HARD_MIN_SIZE_PX,
  useDefaultDrawerSize,
} from "@phoenix/components/core/overlay";

import type { DatasetVersionsDrawerQuery } from "./__generated__/DatasetVersionsDrawerQuery.graphql";
import { DatasetVersionsTimeline } from "./DatasetVersionsTimeline";

const DATASET_VERSIONS_DRAWER_DEFAULT_SIZE_PX = 400;

type DatasetVersionsDrawerProps = {
  datasetId: string;
  onClose: () => void;
};

/**
 * The dataset's version history in a narrow, non-modal side drawer, so it can
 * stay open over any dataset tab while the user keeps working in it
 */
export function DatasetVersionsDrawer({
  datasetId,
  onClose,
}: DatasetVersionsDrawerProps) {
  const { defaultSize, onSizeChange } = useDefaultDrawerSize({
    id: "dataset-versions",
  });
  return (
    <Drawer
      isOpen
      onClose={onClose}
      defaultSize={defaultSize ?? DATASET_VERSIONS_DRAWER_DEFAULT_SIZE_PX}
      minSize={DRAWER_HARD_MIN_SIZE_PX}
      onResize={onSizeChange}
    >
      <Dialog>
        {({ close }) => (
          <DialogContent>
            <DialogHeader>
              <Flex direction="row" gap="size-200" alignItems="center">
                <DialogCloseButton close={close} />
                <DialogTitle>Versions</DialogTitle>
              </Flex>
            </DialogHeader>
            <Suspense fallback={<Loading />}>
              <DatasetVersionsDrawerContent datasetId={datasetId} />
            </Suspense>
          </DialogContent>
        )}
      </Dialog>
    </Drawer>
  );
}

function DatasetVersionsDrawerContent({ datasetId }: { datasetId: string }) {
  const data = useLazyLoadQuery<DatasetVersionsDrawerQuery>(
    graphql`
      query DatasetVersionsDrawerQuery($datasetId: ID!) {
        dataset: node(id: $datasetId) {
          ... on Dataset {
            ...DatasetVersionsTimeline_versions
          }
        }
      }
    `,
    { datasetId }
  );
  return <DatasetVersionsTimeline dataset={data.dataset} />;
}
