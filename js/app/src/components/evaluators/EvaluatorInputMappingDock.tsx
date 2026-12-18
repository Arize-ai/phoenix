import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { createContext, useContext, useEffect, useRef, useState } from "react";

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

type InputMappingDockExpansion = {
  isExpanded: boolean;
  setIsExpanded: (isExpanded: boolean) => void;
};

const InputMappingDockExpansionContext =
  createContext<InputMappingDockExpansion | null>(null);

/**
 * Holds whether the input mapping dock is open for the forms inside it, so a
 * form that remounts, such as one that switches evaluator kind, keeps the
 * dock as the author left it.
 */
export function InputMappingDockExpansionProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [isExpanded, setIsExpanded] = useState(true);
  return (
    <InputMappingDockExpansionContext.Provider
      value={{ isExpanded, setIsExpanded }}
    >
      {children}
    </InputMappingDockExpansionContext.Provider>
  );
}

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
const EvaluatorInputMappingDock = ({
  title,
  unboundCount = 0,
  children,
}: {
  title: string;
  /**
   * How many variables have nothing to read. Shown as a danger counter beside
   * the title when above zero.
   */
  unboundCount?: number;
  /** The description and the mapping rows. */
  children: ReactNode;
}) => {
  const sharedExpansion = useContext(InputMappingDockExpansionContext);
  const [isLocallyExpanded, setIsLocallyExpanded] = useState(true);
  const isExpanded = sharedExpansion?.isExpanded ?? isLocallyExpanded;
  const setIsExpanded = sharedExpansion?.setIsExpanded ?? setIsLocallyExpanded;
  // Reopen a dock the author closed when the first unbound variable appears,
  // and leave it alone until the count goes back to zero and climbs again.
  const previousUnboundCount = useRef(unboundCount);
  useEffect(() => {
    if (previousUnboundCount.current === 0 && unboundCount > 0) {
      setIsExpanded(true);
    }
    previousUnboundCount.current = unboundCount;
  }, [unboundCount, setIsExpanded]);
  return (
    <div css={mappingDockCSS}>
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

const EMPTY_STATE_SUBJECTS: Record<EvaluatorFormKind, string> = {
  prompt: "Variables in the prompt",
  code: "Parameters of the evaluator's function",
  decision: "Variables in the decision's state",
};

const slotNameList = new Intl.ListFormat("en", { type: "conjunction" });

/**
 * The evaluator's input mapping rows in a collapsible dock, with a count of
 * the required variables that have nothing to read.
 */
export const EvaluatorRecordInputMappingDock = ({
  recordKind,
  requiredVariables,
  evaluatorKind,
  canDescribeInputs,
}: {
  recordKind: EvaluatorRecordKind;
  requiredVariables?: readonly string[];
  evaluatorKind: EvaluatorFormKind;
  /** See {@link EvaluatorRecordInputMapping}; defaults to true. */
  canDescribeInputs?: boolean;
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
    >
      {variables.length > 0 ? (
        <Text size="S" color="text-500">
          {`Map evaluator variables to paths on the ${recordNoun}. Unmapped ${slotNameList.format(getEvaluatorSlotNames(recordKind))} read the ${recordNoun} fields of the same name.`}
        </Text>
      ) : null}
      {/* Remount when the record kind changes or PXI replaces the mapping,
          so the rows don't write stale paths back. */}
      <EvaluatorRecordInputMapping
        key={`${recordKind}:${inputMappingRevision}`}
        recordKind={recordKind}
        requiredVariables={requiredVariables}
        canDescribeInputs={canDescribeInputs}
        emptyState={
          <CompactEmptyState
            icon={<Icon svg={<Icons.Plus />} />}
            description={`${EMPTY_STATE_SUBJECTS[evaluatorKind]} appear here, each mapped to the ${recordNoun} data it reads.`}
          />
        }
      />
    </EvaluatorInputMappingDock>
  );
};
