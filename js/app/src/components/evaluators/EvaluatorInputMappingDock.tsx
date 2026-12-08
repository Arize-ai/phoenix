import { css } from "@emotion/react";
import type { ComponentProps, ReactNode } from "react";
import { useEffect, useRef, useState } from "react";

import {
  Counter,
  Icon,
  Icons,
  Disclosure,
  DisclosureGroup,
  DisclosurePanel,
  DisclosureTrigger,
  Flex,
  Text,
} from "@phoenix/components";
import { CompactEmptyState } from "@phoenix/components/core/empty";
import { getEvaluatorRecordNoun } from "@phoenix/components/evaluators/evaluatorContext";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import { EvaluatorRecordInputMapping } from "@phoenix/components/evaluators/EvaluatorRecordInputMapping";
import { getEvaluatorSlotNames } from "@phoenix/components/evaluators/evaluatorSlotDefaults";
import { useUnboundRequiredVariables } from "@phoenix/components/evaluators/useUnboundRequiredVariables";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorRecordKind } from "@phoenix/types";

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

type EvaluatorFormKind = "prompt" | "code" | "decision";

/**
 * Where each declared variable is read from on the record, in the form's
 * {@link EvaluatorInputMappingDock}. Review found the section hard to
 * discover at the end of the scroll, and the mapping is what most often
 * blocks a run, so the dock counts the variables that have nothing to read
 * and reopens when one appears. With no variables declared it says what the
 * section is for instead.
 */
export const EvaluatorRecordInputMappingDock = ({
  recordKind,
  requiredVariables,
  evaluatorKind,
  canDescribeInputs,
  filterInitialMapping,
}: {
  recordKind: EvaluatorRecordKind;
  requiredVariables?: readonly string[];
  evaluatorKind: EvaluatorFormKind;
  /** See {@link EvaluatorRecordInputMapping}; defaults to true. */
  canDescribeInputs?: boolean;
  /** See {@link EvaluatorRecordInputMapping}. */
  filterInitialMapping?: ComponentProps<
    typeof EvaluatorRecordInputMapping
  >["filterInitialMapping"];
}) => {
  const variables = useEvaluatorInputVariables();
  const unboundVariables = useUnboundRequiredVariables({
    variables,
    requiredVariables,
    recordKind,
  });
  const inputMappingRevision = useEvaluatorStore(
    (state) => state.inputMappingRevision ?? 0
  );
  const recordNoun = getEvaluatorRecordNoun(recordKind);
  return (
    <EvaluatorInputMappingDock
      title={
        evaluatorKind === "prompt" ? "Map Prompt Variables" : "Input Mapping"
      }
      unboundCount={unboundVariables.length}
      testId="evaluator-mapping-dock"
    >
      {/* With nothing to map, the empty state says what the section is for
          instead. */}
      {variables.length > 0 ? (
        <Text size="S" color="text-500">
          {`Map evaluator variables to paths on the ${recordNoun}. Unmapped ${formatSlotNameList(getEvaluatorSlotNames(recordKind))} read the ${recordNoun} fields of the same name.`}
        </Text>
      ) : null}
      {/* Keyed so the rows rebuild against the new record kind rather than
          carrying the previous one's paths forward, and against a
          mapping PXI replaced rather than writing the old one back. */}
      <EvaluatorRecordInputMapping
        key={`${recordKind}:${inputMappingRevision}`}
        recordKind={recordKind}
        filterInitialMapping={filterInitialMapping}
        requiredVariables={requiredVariables}
        canDescribeInputs={canDescribeInputs}
        emptyState={
          <CompactEmptyState
            icon={<Icon svg={<Icons.Plus />} />}
            description={
              evaluatorKind === "prompt"
                ? `Variables in the prompt appear here, each mapped to the ${recordNoun} data it reads.`
                : evaluatorKind === "decision"
                  ? `Variables in the decision's state appear here, each mapped to the ${recordNoun} data it reads.`
                  : `Parameters of the evaluator's function appear here, each mapped to the ${recordNoun} data it reads.`
            }
          />
        }
      />
    </EvaluatorInputMappingDock>
  );
};

function formatSlotNameList(slotNames: readonly string[]): string {
  return `${slotNames.slice(0, -1).join(", ")}, and ${slotNames[slotNames.length - 1]}`;
}
