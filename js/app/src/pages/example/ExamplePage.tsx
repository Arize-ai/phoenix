import { useLocation, useNavigate, useParams } from "react-router";

import { Drawer } from "@phoenix/components";
import {
  DRAWER_DEFAULT_MIN_SIZE,
  useDefaultDrawerSize,
} from "@phoenix/components/core/overlay";

import { ExampleDetailsDialog } from "./ExampleDetailsDialog";

/**
 * A page that shows the details of a dataset example.
 */
export function ExamplePage() {
  const { exampleId, datasetId } = useParams();
  const navigate = useNavigate();
  const { search } = useLocation();
  const { defaultSize, onSizeChange } = useDefaultDrawerSize({
    id: "example-details",
  });

  return (
    <Drawer
      isOpen
      onClose={() =>
        navigate({ pathname: `/datasets/${datasetId}/examples`, search })
      }
      defaultSize={defaultSize}
      minSize={DRAWER_DEFAULT_MIN_SIZE}
      onResize={onSizeChange}
    >
      <ExampleDetailsDialog exampleId={exampleId as string} />
    </Drawer>
  );
}
