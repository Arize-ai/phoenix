import { css } from "@emotion/react";
import { type ReactNode, useId } from "react";

import { Heading } from "@phoenix/components";

const overviewCardSectionCSS = css`
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-150);

  .overview-card-section__grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: var(--global-dimension-size-150);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  /* Three columns would leave the fourth card alone on its row. */
  .overview-card-section__grid[data-num-cards="4"] {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  @container (width < 800px) {
    .overview-card-section__grid[data-num-medium-columns="2"] {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @container (width < 600px) {
    .overview-card-section__grid[data-num-medium-columns] {
      grid-template-columns: minmax(0, 1fr);
    }
  }
`;

/**
 * A heading over a grid of overview cards.
 */
export function OverviewCardSection({
  title,
  numMediumColumns,
  cards,
}: {
  title: string;
  /** The number of columns between a wide page and a single column. */
  numMediumColumns: 2 | 3;
  cards: readonly { id: string; card: ReactNode }[];
}) {
  const headingId = useId();
  return (
    <section css={overviewCardSectionCSS} aria-labelledby={headingId}>
      <Heading id={headingId} level={3} weight="heavy">
        {title}
      </Heading>
      <ul
        className="overview-card-section__grid"
        data-num-cards={cards.length}
        data-num-medium-columns={numMediumColumns}
      >
        {cards.map(({ id, card }) => (
          <li key={id}>{card}</li>
        ))}
      </ul>
    </section>
  );
}
