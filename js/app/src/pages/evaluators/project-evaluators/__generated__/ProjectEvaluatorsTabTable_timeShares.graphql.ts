/**
 * @generated SignedSource<<bed0e9d5d9800641167aca6a89bba6d4>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type ProjectEvaluatorsTabTable_timeShares$data = {
  readonly evaluationActivity: {
    readonly excludesUntracedEvaluators: boolean;
    readonly groups: ReadonlyArray<{
      readonly evaluationSeconds: number | null;
      readonly projectEvaluator: {
        readonly id: string;
      } | null;
    }>;
  };
  readonly " $fragmentType": "ProjectEvaluatorsTabTable_timeShares";
};
export type ProjectEvaluatorsTabTable_timeShares$key = {
  readonly " $data"?: ProjectEvaluatorsTabTable_timeShares$data;
  readonly " $fragmentSpreads": FragmentRefs<"ProjectEvaluatorsTabTable_timeShares">;
};

const node: ReaderInlineDataFragment = {
  "kind": "InlineDataFragment",
  "name": "ProjectEvaluatorsTabTable_timeShares"
};

(node as any).hash = "161c44df3f8bae20eaa4ca31fa53bbb6";

export default node;
