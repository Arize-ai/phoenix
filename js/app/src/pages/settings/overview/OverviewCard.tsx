import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { Suspense } from "react";
import { useLocation } from "react-router";

import {
  Icon,
  Link,
  Skeleton,
  Text,
  TextSkeleton,
  VisuallyHidden,
} from "@phoenix/components";
import { ErrorBoundary } from "@phoenix/components/exception";

const overviewCardCSS = css`
  position: relative;
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-175);
  box-sizing: border-box;
  padding: calc(
    var(--global-dimension-size-200) - var(--global-border-size-thin)
  );
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);

  &:hover {
    border-color: var(--global-color-gray-400);
  }

  .overview-card__header,
  .overview-card__body {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--global-dimension-size-150);
    min-width: 0;
    white-space: nowrap;
  }

  .overview-card__header {
    height: var(--global-line-height-s);
  }

  /* The body lets clicks through to the link. A positioned chart or a
     translucent icon would otherwise sit above the link's hit area. */
  .overview-card__body {
    height: var(--global-dimension-size-350);
    pointer-events: none;
  }

  .overview-card__name {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-100);
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-s);
  }

  /* The link's hit area and focus ring are the whole card. */
  .overview-card__link::after {
    content: "";
    position: absolute;
    inset: calc(-1 * var(--global-border-size-thin));
    border-radius: var(--global-rounding-medium);
  }

  .overview-card__link:focus-visible {
    outline: none;
  }

  .overview-card__link:focus-visible::after {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: var(--focus-ring-offset);
  }

  /* A routine link is a hint, since the whole card already opens the section.
     It stays visible where there is no hover to reveal it, and a next step is
     always visible. */
  @media (hover: hover) {
    .overview-card__link:not(:has(.overview-card__next-step)) {
      opacity: 0;
      transition: opacity 0.12s;
    }

    &:hover .overview-card__link,
    .overview-card__link:focus-visible {
      opacity: 1;
    }
  }

  .overview-card__summary {
    display: flex;
    align-items: baseline;
    gap: var(--global-dimension-size-100);
    min-width: 0;
  }

  .overview-card__value {
    overflow: hidden;
    text-overflow: ellipsis;
    font-variant-numeric: tabular-nums;
  }

  .overview-card__qualifier {
    flex: none;
  }

  .overview-card__visual {
    display: flex;
    flex: none;
    align-items: center;
  }

  .overview-card__body[data-dimmed="true"] svg {
    opacity: 0.4;
  }

  /* A chart gives way to the value it illustrates: it shrinks first, then
     goes. */
  .overview-card__summary:has(+ .overview-card__chart) {
    flex: none;
  }

  .overview-card__chart {
    flex: 0 1 var(--global-dimension-size-1200);
    min-width: var(--global-dimension-size-400);
  }

  @container (width < 200px) {
    .overview-card__chart {
      display: none;
    }
  }
`;

/**
 * What a card says about its section: one value, at most one short qualifier
 * and one visual.
 */
export type OverviewSummary = {
  value: string;
  /** Whether the value is a word, such as a model name, and not a figure. */
  isWord?: boolean;
  /** Whether the section is empty, off or not usable yet. */
  isDimmed?: boolean;
  qualifier?: string;
  visual?: ReactNode;
  /** A small chart as the visual; it shrinks and then hides in a narrow card. */
  chart?: ReactNode;
  /** What to do next in a section that has nothing yet. */
  nextStep?: "Add" | "Create";
};

/** Renders part of a card from the section's summary. */
export type RenderOverviewSummary = (summary: OverviewSummary) => ReactNode;

export const NONE_SUMMARY: OverviewSummary = {
  value: "None",
  isWord: true,
  isDimmed: true,
};

export const OFF_SUMMARY: OverviewSummary = {
  value: "Off",
  isWord: true,
  isDimmed: true,
};

const FAILED_SUMMARY: OverviewSummary = {
  value: "—",
  isDimmed: true,
  qualifier: "couldn’t load",
};

function OverviewCardBody({ summary }: { summary: OverviewSummary }) {
  const { value, isWord, isDimmed = false, qualifier, visual, chart } = summary;
  return (
    <div className="overview-card__body" data-dimmed={isDimmed}>
      <span className="overview-card__summary">
        <Text
          className="overview-card__value"
          size={isWord ? "M" : "L"}
          weight="heavy"
          color={isDimmed ? "text-700" : "text-900"}
        >
          {value}
        </Text>
        {qualifier ? (
          <Text className="overview-card__qualifier" size="XS" color="text-700">
            {qualifier}
          </Text>
        ) : null}
      </span>
      {visual ? <span className="overview-card__visual">{visual}</span> : null}
      {chart ? <div className="overview-card__chart">{chart}</div> : null}
    </div>
  );
}

function FailedOverviewCardBody() {
  return <OverviewCardBody summary={FAILED_SUMMARY} />;
}

function OverviewCardBodySkeleton({ name }: { name: string }) {
  return (
    <div
      className="overview-card__body"
      role="status"
      aria-label={`Loading ${name}`}
    >
      <TextSkeleton size="L" width="var(--global-dimension-size-700)" />
      <Skeleton
        width="var(--global-dimension-size-1000)"
        height="var(--global-dimension-size-350)"
        borderRadius="full"
      />
    </div>
  );
}

/**
 * The text of a card's link, which names the section to assistive technology.
 */
function OverviewCardLinkText({
  name,
  text,
  isNextStep = false,
}: {
  name: string;
  text: string;
  isNextStep?: boolean;
}) {
  return (
    <>
      <span
        aria-hidden
        className={isNextStep ? "overview-card__next-step" : undefined}
      >
        {text}
      </span>
      <VisuallyHidden>{`${text}: ${name}`}</VisuallyHidden>
    </>
  );
}

export type OverviewCardProps = {
  name: string;
  icon: ReactNode;
  to: string;
  /** The link's text, unless the summary has a next step. */
  linkLabel: "Manage" | "View" | "Connect";
  /**
   * Renders what `render` returns for the section's summary, and may suspend
   * or throw while reading it. The card calls it for the link and again for
   * the body, so that the link is one element that keeps the keyboard focus
   * when the summary arrives.
   */
  renderSummary: (render: RenderOverviewSummary) => ReactNode;
};

/**
 * A settings section at a glance. The whole card is the hit area of its one
 * link. The name, icon and link show at once; the value and visual load, and
 * can fail, on their own.
 */
export function OverviewCard({
  name,
  icon,
  to,
  linkLabel,
  renderSummary,
}: OverviewCardProps) {
  // Opening the page again loads new queries without remounting its cards, so
  // each navigation clears an error from the queries before.
  const { key: navigationKey } = useLocation();
  return (
    <div className="overview-card" css={overviewCardCSS}>
      <div className="overview-card__header">
        <span className="overview-card__name">
          <Icon svg={icon} aria-hidden />
          <Text color="text-700">{name}</Text>
        </span>
        <Link to={to} className="overview-card__link">
          <ErrorBoundary
            fallback={() => (
              <OverviewCardLinkText name={name} text={linkLabel} />
            )}
            // The body reads the same summary and reports the error.
            isExpectedError={() => true}
            resetKey={navigationKey}
          >
            <Suspense
              fallback={<OverviewCardLinkText name={name} text={linkLabel} />}
            >
              {renderSummary(({ nextStep }) => (
                <OverviewCardLinkText
                  name={name}
                  text={nextStep ?? linkLabel}
                  isNextStep={nextStep != null}
                />
              ))}
            </Suspense>
          </ErrorBoundary>
        </Link>
      </div>
      <ErrorBoundary fallback={FailedOverviewCardBody} resetKey={navigationKey}>
        <Suspense fallback={<OverviewCardBodySkeleton name={name} />}>
          {renderSummary((summary) => (
            <OverviewCardBody summary={summary} />
          ))}
        </Suspense>
      </ErrorBoundary>
    </div>
  );
}
