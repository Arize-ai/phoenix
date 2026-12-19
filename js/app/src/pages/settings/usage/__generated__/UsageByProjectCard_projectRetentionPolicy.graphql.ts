/**
 * @generated SignedSource<<a39341c9f9ebb00ccf2b02568ee8ee66>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type UsageByProjectCard_projectRetentionPolicy$data = {
  readonly traceRetentionPolicy: {
    readonly id: string;
    readonly name: string;
    readonly rule: {
      readonly __typename: "TraceRetentionRuleMaxCount";
      readonly maxCount: number;
    } | {
      readonly __typename: "TraceRetentionRuleMaxDays";
      readonly maxDays: number;
    } | {
      readonly __typename: "TraceRetentionRuleMaxDaysOrCount";
      readonly maxCount: number;
      readonly maxDays: number;
    } | {
      // This will never be '%other', but we need some
      // value in case none of the concrete values match.
      readonly __typename: "%other";
    };
  };
  readonly " $fragmentType": "UsageByProjectCard_projectRetentionPolicy";
};
export type UsageByProjectCard_projectRetentionPolicy$key = {
  readonly " $data"?: UsageByProjectCard_projectRetentionPolicy$data;
  readonly " $fragmentSpreads": FragmentRefs<"UsageByProjectCard_projectRetentionPolicy">;
};

const node: ReaderInlineDataFragment = {
  "kind": "InlineDataFragment",
  "name": "UsageByProjectCard_projectRetentionPolicy"
};

(node as any).hash = "d6136fe3276ad7807db67562625504ed";

export default node;
