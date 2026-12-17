import { css } from "@emotion/react";
import { Suspense } from "react";
import { useLoaderData } from "react-router";
import invariant from "tiny-invariant";

import { Icon, Icons, LinkButton, PageHeader, View } from "@phoenix/components";
import { TableSkeleton } from "@phoenix/components/table";
import { useViewerCanModify } from "@phoenix/contexts";
import { useOwnedPreloadedQuery } from "@phoenix/hooks";

import type { automationsLoaderQuery } from "./__generated__/automationsLoaderQuery.graphql";
import type { AutomationsLoaderType } from "./automationsLoader";
import { automationsLoaderGql } from "./automationsLoader";
import { AutomationsTable } from "./AutomationsTable";

const mainCSS = css`
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  .automations-page__content {
    flex: 1 1 auto;
    overflow: auto;
  }
`;

export function AutomationsPage() {
  const canModify = useViewerCanModify();
  return (
    <main css={mainCSS}>
      <View borderBottomColor="default" borderBottomWidth="thin" flex="none">
        <PageHeader
          title="Automations"
          subTitle="Run the Phoenix assistant on a schedule and read what it found."
          extra={
            canModify ? (
              <LinkButton
                to="/automations/new"
                variant="primary"
                size="M"
                leadingVisual={<Icon svg={<Icons.Plus />} />}
              >
                New automation
              </LinkButton>
            ) : null
          }
        />
      </View>
      <div className="automations-page__content">
        <Suspense fallback={<TableSkeleton rowCount="fill" />}>
          <AutomationsPageContent />
        </Suspense>
      </div>
    </main>
  );
}

function AutomationsPageContent() {
  const loaderData = useLoaderData<AutomationsLoaderType>();
  invariant(loaderData, "loaderData is required");
  const data = useOwnedPreloadedQuery<automationsLoaderQuery>({
    query: automationsLoaderGql,
    queryRef: loaderData,
  });
  return <AutomationsTable query={data} />;
}
