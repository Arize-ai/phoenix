import type { ReactNode } from "react";
import { useState } from "react";

import {
  Card,
  CopyToClipboardButton,
  ExpandableContent,
  Flex,
  ProgressCircle,
  SegmentedControl,
  SegmentedControlItem,
  Text,
  View,
} from "@phoenix/components";
import { DecisionAnswerList } from "@phoenix/components/decision/DecisionAnswerList";
import { getDecisionRunAnswers } from "@phoenix/components/experiment/decisionRunOutput";
import { ExperimentOutputContent } from "@phoenix/components/experiment/ExperimentOutputContent";
import { ExperimentRunErrorContent } from "@phoenix/pages/experiment/ExperimentRunErrorContent";
import { assertUnreachable } from "@phoenix/typeUtils";
import { formatContentAsString } from "@phoenix/utils/jsonUtils";
import { intFormatter } from "@phoenix/utils/numberFormatUtils";

import { ExperimentCompareLaneEmpty } from "./ExperimentCompareLaneEmpty";
import { getMissingRunMessage } from "./experimentCompareLaneRuns";
import type { CompareLane } from "./experimentCompareLaneTypes";
import { useCompareLaneRun } from "./useExperimentCompareLaneRunGroup";

type DecisionOutputView = "answers" | "json";

/** About 16 lines of body text */
const COLLAPSED_OUTPUT_HEIGHT_PX = 320;

/**
 * The Output card around content that can be long: it is clamped, and the
 * expanded state is the caller's so both lanes open and close together and
 * stay aligned.
 */
function ExpandableOutputCard({
  subTitle,
  extra,
  isExpanded,
  onExpandedChange,
  children,
}: {
  subTitle?: string;
  extra: ReactNode;
  isExpanded: boolean;
  onExpandedChange: (isExpanded: boolean) => void;
  children: ReactNode;
}) {
  return (
    <Card title="Output" subTitle={subTitle} extra={extra}>
      <ExpandableContent
        height={COLLAPSED_OUTPUT_HEIGHT_PX}
        expandedBehavior="grow"
        isExpanded={isExpanded}
        onExpandedChange={onExpandedChange}
      >
        <View padding="size-200">{children}</View>
      </ExpandableContent>
    </Card>
  );
}

/**
 * A lane's Output cell: the shown run's output, its error, or what a run
 * still being generated has produced so far. A decision run's output is drawn
 * as its answers, with the JSON behind a toggle.
 */
export function ExperimentCompareLaneOutput({
  exampleId,
  lane,
  isExpanded,
  onExpandedChange,
}: {
  exampleId: string;
  lane: CompareLane;
  isExpanded: boolean;
  onExpandedChange: (isExpanded: boolean) => void;
}) {
  const { runState } = useCompareLaneRun({ exampleId, lane });
  const [decisionOutputView, setDecisionOutputView] =
    useState<DecisionOutputView>("answers");
  switch (runState.type) {
    case "no-runs":
    case "missing-repetition":
      return (
        <ExperimentCompareLaneEmpty
          message={getMissingRunMessage(runState.type)}
        />
      );
    case "pending":
      return (
        <ExpandableOutputCard
          extra={
            <ProgressCircle isIndeterminate size="S" aria-label="Generating" />
          }
          isExpanded={isExpanded}
          onExpandedChange={onExpandedChange}
        >
          {runState.partialOutput ? (
            <ExperimentOutputContent value={runState.partialOutput} />
          ) : (
            <Text color="text-500" fontStyle="italic">
              Generating...
            </Text>
          )}
        </ExpandableOutputCard>
      );
    case "errored":
      return (
        <Card
          title="Output"
          extra={<CopyToClipboardButton text={runState.run.error ?? ""} />}
        >
          <View padding="size-200">
            <ExperimentRunErrorContent error={runState.run.error ?? ""} />
          </View>
        </Card>
      );
    case "completed": {
      const outputText = formatContentAsString(runState.run.output, {
        unquotePlainString: true,
      });
      const decisionAnswers = getDecisionRunAnswers({
        questions: lane.experiment.decisionQuestions,
        output: runState.run.output,
      });
      if (decisionAnswers == null) {
        return (
          <ExpandableOutputCard
            subTitle={`${intFormatter(outputText.length)} chars`}
            extra={<CopyToClipboardButton text={outputText} />}
            isExpanded={isExpanded}
            onExpandedChange={onExpandedChange}
          >
            <ExperimentOutputContent value={runState.run.output} />
          </ExpandableOutputCard>
        );
      }
      return (
        <ExpandableOutputCard
          extra={
            <Flex direction="row" gap="size-100" alignItems="center">
              <SegmentedControl
                aria-label="Output view"
                size="S"
                selectedKey={decisionOutputView}
                onSelectionChange={(key) =>
                  setDecisionOutputView(key === "json" ? "json" : "answers")
                }
              >
                <SegmentedControlItem id="answers">
                  Answers
                </SegmentedControlItem>
                <SegmentedControlItem id="json">JSON</SegmentedControlItem>
              </SegmentedControl>
              <CopyToClipboardButton text={outputText} />
            </Flex>
          }
          isExpanded={isExpanded}
          onExpandedChange={onExpandedChange}
        >
          {decisionOutputView === "answers" ? (
            <DecisionAnswerList answers={decisionAnswers} />
          ) : (
            <ExperimentOutputContent value={runState.run.output} />
          )}
        </ExpandableOutputCard>
      );
    }
    default:
      return assertUnreachable(runState);
  }
}
