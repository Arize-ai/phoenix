import { css } from "@emotion/react";
import { Suspense, use } from "react";
import type { PreloadedQuery } from "react-relay";
import { usePreloadedQuery } from "react-relay";
import { useLoaderData } from "react-router";
import invariant from "tiny-invariant";

import { Card, CopyField, CopyInput, Label, Text } from "@phoenix/components";
import { PlatformVersionStatus } from "@phoenix/components/nav";
import { BASE_URL, VERSION } from "@phoenix/config";
import type { settingsGeneralPageLoaderQuery } from "@phoenix/pages/settings/__generated__/settingsGeneralPageLoaderQuery.graphql";
import type { settingsGeneralPageLoaderType } from "@phoenix/pages/settings/settingsGeneralPageLoader";
import {
  GENERAL_USAGE_NUM_DAYS,
  settingsGeneralPageLoaderGQL,
} from "@phoenix/pages/settings/settingsGeneralPageLoader";
import {
  UsageSummaryCard,
  UsageSummaryCardSkeleton,
} from "@phoenix/pages/settings/usage/UsageSummaryCard";

const pageCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  width: 100%;
`;

const platformFormCSS = css`
  display: grid;
  // minmax(0, 1fr) lets the columns shrink below their content's min-content
  // width so a long hostname can't push the card past the viewport.
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--global-dimension-size-200);
  padding: var(--global-dimension-size-200);

  @media (max-width: 700px) {
    grid-template-columns: minmax(0, 1fr);
  }

  .platform-form__status {
    grid-column: 1 / -1;
  }

  .platform-form__status:empty {
    display: none;
  }
`;

function GeneralUsageSummary({
  queryRef,
  currentStart,
}: {
  queryRef: PreloadedQuery<settingsGeneralPageLoaderQuery>;
  currentStart: Date;
}) {
  const data = usePreloadedQuery<settingsGeneralPageLoaderQuery>(
    settingsGeneralPageLoaderGQL,
    queryRef
  );
  return (
    <UsageSummaryCard
      query={data}
      numDays={GENERAL_USAGE_NUM_DAYS}
      currentStart={currentStart}
    />
  );
}

/**
 * The usage summary of a viewer who may read usage, with a skeleton while it
 * loads. Suspends until the viewer's access is known and renders nothing for
 * other viewers.
 */
function GeneralUsage({
  usageQueryRef,
  currentStart,
}: {
  usageQueryRef: Promise<PreloadedQuery<settingsGeneralPageLoaderQuery> | null>;
  currentStart: Date;
}) {
  const queryRef = use(usageQueryRef);
  if (queryRef == null) {
    return null;
  }
  return (
    <Suspense fallback={<UsageSummaryCardSkeleton />}>
      <GeneralUsageSummary queryRef={queryRef} currentStart={currentStart} />
    </Suspense>
  );
}

export function SettingsGeneralPage() {
  const loaderData = useLoaderData<settingsGeneralPageLoaderType>();
  invariant(loaderData, "loaderData is required");
  return (
    <div css={pageCSS}>
      <Card title="Platform">
        <form css={platformFormCSS}>
          <CopyField value={BASE_URL}>
            <Label>Hostname</Label>
            <CopyInput />
            <Text slot="description">Connect to Phoenix over HTTP</Text>
          </CopyField>
          <CopyField value={VERSION}>
            <Label>Platform Version</Label>
            <CopyInput />
            <Text slot="description">The version of the Phoenix server</Text>
          </CopyField>
          <div className="platform-form__status">
            <PlatformVersionStatus />
          </div>
        </form>
      </Card>
      <Suspense fallback={null}>
        <GeneralUsage
          usageQueryRef={loaderData.usageQueryRef}
          currentStart={loaderData.timeRanges.current.start}
        />
      </Suspense>
    </div>
  );
}
