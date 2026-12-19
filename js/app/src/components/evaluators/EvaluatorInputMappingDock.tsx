import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";

import {
  Counter,
  Disclosure,
  DisclosureGroup,
  DisclosurePanel,
  DisclosureTrigger,
  Flex,
  Text,
} from "@phoenix/components";
import { EvaluatorInputMapping } from "@phoenix/components/evaluators/EvaluatorInputMapping";

/**
 * The input mapping of an evaluator form, docked to the bottom of the form's
 * left panel (see `leftDock` on {@link EvaluatorForm}) so it stays in view
 * while the prompt or code above it scrolls.
 *
 * It starts open and only the author collapses it; a collapsed dock opens
 * again on its own the moment `unboundCount` rises from zero. Open, it grows
 * with its rows up to half the panel and scrolls past that; it is not
 * dragged to a size. It is drawn as an accordion item, the design system's
 * pattern for a section that collapses.
 */
export const EvaluatorInputMappingDock = ({
  title,
  unboundCount = 0,
  testId,
  children,
}: {
  title: string;
  /**
   * How many variables have nothing to read. Shown as a danger counter beside
   * the title when above zero.
   */
  unboundCount?: number;
  testId?: string;
  /** The description and the mapping rows. */
  children: ReactNode;
}) => {
  const [isExpanded, setIsExpanded] = useState(true);
  // Reopen a dock the author closed when the first unbound variable appears,
  // and leave it alone until the count goes back to zero and climbs again.
  const previousUnboundCount = useRef(unboundCount);
  useEffect(() => {
    if (previousUnboundCount.current === 0 && unboundCount > 0) {
      setIsExpanded(true);
    }
    previousUnboundCount.current = unboundCount;
  }, [unboundCount]);
  return (
    <div css={mappingDockCSS} data-testid={testId}>
      {/* A one-item accordion, so the dock is drawn by the design system's
          own disclosure: its trigger bar, chevron, rule and hover. The group
          drops the rule a collapsed last item would draw against the footer. */}
      <DisclosureGroup
        expandedKeys={isExpanded ? [MAPPING_DOCK_KEY] : []}
        onExpandedChange={(keys) => setIsExpanded(keys.has(MAPPING_DOCK_KEY))}
      >
        <Disclosure id={MAPPING_DOCK_KEY}>
          <DisclosureTrigger arrowPosition="end">
            <Flex direction="row" alignItems="center" gap="size-100">
              {title}
              {unboundCount > 0 ? (
                <Counter variant="danger" count={unboundCount} />
              ) : null}
            </Flex>
          </DisclosureTrigger>
          <DisclosurePanel>
            {/* The trigger is a button, so a description lives here rather
                than as a help popover inside it: a button cannot hold one. */}
            <div className="mapping-dock__body">{children}</div>
          </DisclosurePanel>
        </Disclosure>
      </DisclosureGroup>
    </div>
  );
};

const MAPPING_DOCK_KEY = "mapping";

const mappingDockCSS = css`
  // The dock scrolls as a whole (see EvaluatorForm), so the trigger sticks
  // to its top while the rows pass under it. Scrolling one region rather
  // than the body alone keeps a single scrollbar gutter, the same width as
  // the form's, beside both the trigger and the rows.
  .disclosure__trigger {
    position: sticky;
    top: 0;
    z-index: 1;
    background-color: var(--global-background-color-default);
  }
  .mapping-dock__body {
    display: flex;
    flex-direction: column;
    // Description to fields, as in the sections above.
    gap: var(--global-dimension-size-200);
    padding: var(--global-dimension-size-200);
  }
`;

type DatasetEvaluatorKind = "prompt" | "code" | "decision";

/** How each kind of evaluator reads the example when a variable is unmapped. */
const DATASET_MAPPING_DESCRIPTIONS: Record<DatasetEvaluatorKind, string> = {
  prompt:
    "Map prompt variables to fields on the example. Variables left blank are matched to fields of the same name.",
  code: "Map evaluator arguments to fields on the example. Arguments are auto-detected from your code.",
  decision:
    "Map inputs to fields on the example. Inputs named input, output, reference, or metadata fill from the example when left blank.",
};

/**
 * The {@link EvaluatorInputMappingDock} of a dataset evaluator form: where
 * each of the evaluator's variables is read from on a dataset example.
 * Mapping is optional here, so the dock never counts unbound variables.
 */
export const DatasetEvaluatorInputMappingDock = ({
  evaluatorKind,
}: {
  evaluatorKind: DatasetEvaluatorKind;
}) => {
  return (
    <EvaluatorInputMappingDock
      title={
        evaluatorKind === "prompt" ? "Map Prompt Variables" : "Input Mapping"
      }
      testId="dataset-evaluator-mapping-dock"
    >
      <Text size="S" color="text-500">
        {DATASET_MAPPING_DESCRIPTIONS[evaluatorKind]}
      </Text>
      <EvaluatorInputMapping />
    </EvaluatorInputMappingDock>
  );
};
