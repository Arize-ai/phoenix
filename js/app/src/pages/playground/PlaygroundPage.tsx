import { Suspense } from "react";
import { useLoaderData, useSearchParams } from "react-router";

import { Playground } from "./Playground";
import type { PlaygroundPageLoaderData } from "./playgroundPageLoader";
import { buildPlaygroundPropsFromLoaderData } from "./playgroundPageLoader";
import { PlaygroundPageSkeleton } from "./PlaygroundPageSkeleton";
import { resolvePlaygroundDatasetId } from "./playgroundURLSearchParamsUtils";

export function PlaygroundPage() {
  const loaderData = useLoaderData<PlaygroundPageLoaderData>();
  const [searchParams] = useSearchParams();

  const playgroundProps = buildPlaygroundPropsFromLoaderData(
    loaderData ?? null
  );

  const isDatasetMode =
    resolvePlaygroundDatasetId({
      searchParams,
      storeDatasetId: playgroundProps.datasetId ?? null,
    }) != null;

  return (
    <Suspense
      fallback={
        <PlaygroundPageSkeleton
          workspaceMode={isDatasetMode ? "dataset" : "manual"}
        />
      }
    >
      <Playground {...playgroundProps} />
    </Suspense>
  );
}
