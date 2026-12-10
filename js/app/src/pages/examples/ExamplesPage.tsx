import { css } from "@emotion/react";
import { Suspense, useState } from "react";
import { Group, Panel } from "react-resizable-panels";
import { Outlet, useLoaderData, useSearchParams } from "react-router";
import invariant from "tiny-invariant";
import { useStore } from "zustand";

import { ConfirmNavigationDialog } from "@phoenix/components/ConfirmNavigation";
import { OPEN_VERSIONS_PARAM } from "@phoenix/constants/searchParams";
import {
  useOwnedPreloadedQuery,
  useUnsavedChangesBlocker,
} from "@phoenix/hooks";
import { DatasetVersionsAsidePanel } from "@phoenix/pages/dataset/versions";
import { ExamplesFilterBar } from "@phoenix/pages/examples/ExamplesFilterBar";
import { ExamplesFilterProvider } from "@phoenix/pages/examples/ExamplesFilterContext";
import {
  createEditableTableStore,
  getEditableTableChangeCount,
  hasEditableTableUnsavedChanges,
} from "@phoenix/store/editableTableStore";

import type { examplesLoaderQuery } from "./__generated__/examplesLoaderQuery.graphql";
import type { DatasetExampleTableRow } from "./datasetExampleTableTypes";
import type { examplesLoader } from "./examplesLoader";
import { examplesLoaderGql } from "./examplesLoader";
import { ExamplesTable } from "./ExamplesTable";
import { describeUnsavedExampleChanges } from "./unsavedExampleChanges";

/**
 * Positions the table's floating toolbars over the table rather than over the
 * versions aside beside it
 */
const tablePanelContentCSS = css`
  position: relative;
  height: 100%;
  display: flex;
  flex-direction: column;
`;

export function ExamplesPage() {
  // One edit session per mounted page. DatasetPage keys its subtree on the
  // dataset, so a change of dataset starts from a fresh store.
  const [editStore] = useState(() =>
    createEditableTableStore<DatasetExampleTableRow>({
      getRowId: (row) => row.id,
    })
  );
  const loaderData = useLoaderData<typeof examplesLoader>();
  invariant(loaderData, "loaderData is required");
  const data = useOwnedPreloadedQuery<examplesLoaderQuery>({
    query: examplesLoaderGql,
    queryRef: loaderData,
  });
  // An edit session lives only in memory, so leaving the page drops it.
  const changeCount = useStore(editStore, getEditableTableChangeCount);
  const hasUnsavedChanges = useStore(editStore, hasEditableTableUnsavedChanges);
  const blocker = useUnsavedChangesBlocker({ hasUnsavedChanges });
  const [searchParams, setSearchParams] = useSearchParams();
  const isOpenVersionsRequested =
    searchParams.get(OPEN_VERSIONS_PARAM) === "true";
  const [isVersionsAsideToggledOpen, setIsVersionsAsideToggledOpen] =
    useState(false);
  const isVersionsAsideOpen =
    isVersionsAsideToggledOpen || isOpenVersionsRequested;
  const setIsVersionsAsideOpen = (isOpen: boolean) => {
    setIsVersionsAsideToggledOpen(isOpen);
    if (!isOpen && isOpenVersionsRequested) {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          next.delete(OPEN_VERSIONS_PARAM);
          return next;
        },
        { replace: true }
      );
    }
  };
  return (
    <ExamplesFilterProvider>
      <ExamplesFilterBar
        editStore={editStore}
        isVersionsAsideOpen={isVersionsAsideOpen}
        onIsVersionsAsideOpenChange={setIsVersionsAsideOpen}
      />
      <Group
        orientation="horizontal"
        id="examples-table-layout"
        css={css`
          flex: 1 1 auto;
          min-height: 0;
        `}
      >
        <Panel>
          <div css={tablePanelContentCSS}>
            <ExamplesTable dataset={data.dataset} editStore={editStore} />
          </div>
        </Panel>
        <DatasetVersionsAsidePanel
          datasetId={data.dataset.id}
          isOpen={isVersionsAsideOpen}
          onIsOpenChange={setIsVersionsAsideOpen}
        />
      </Group>
      <ConfirmNavigationDialog
        blocker={blocker}
        message={`Leaving this page will discard ${describeUnsavedExampleChanges(
          { count: changeCount }
        )}.`}
      />
      <Suspense>
        <Outlet />
      </Suspense>
    </ExamplesFilterProvider>
  );
}
