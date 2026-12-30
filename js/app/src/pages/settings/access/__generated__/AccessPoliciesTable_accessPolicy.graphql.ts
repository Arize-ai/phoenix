/**
 * @generated SignedSource<<bc65ee493a1bce075bed9881249c8fec>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
export type AccessPermission = "MANAGE_ACCESS" | "READ" | "WRITE";
import { FragmentRefs } from "relay-runtime";
export type AccessPoliciesTable_accessPolicy$data = {
  readonly conditions: ReadonlyArray<{
    readonly resourceAttributeKey: string;
  }>;
  readonly id: string;
  readonly name: string | null;
  readonly permissionSet: {
    readonly permissions: ReadonlyArray<AccessPermission>;
  };
  readonly project: {
    readonly id: string;
    readonly name: string;
  } | null;
  readonly subject: {
    readonly __typename: "User";
    readonly id: string;
    readonly profilePictureUrl: string | null;
    readonly username: string;
  } | {
    readonly __typename: "UserGroup";
    readonly displayName: string | null;
    readonly groupKey: string;
    readonly id: string;
    readonly memberCount: number;
  } | {
    readonly __typename: "UserRole";
    readonly id: string;
    readonly name: string;
  } | {
    // This will never be '%other', but we need some
    // value in case none of the concrete values match.
    readonly __typename: "%other";
  } | null;
  readonly " $fragmentType": "AccessPoliciesTable_accessPolicy";
};
export type AccessPoliciesTable_accessPolicy$key = {
  readonly " $data"?: AccessPoliciesTable_accessPolicy$data;
  readonly " $fragmentSpreads": FragmentRefs<"AccessPoliciesTable_accessPolicy">;
};

const node: ReaderInlineDataFragment = {
  "kind": "InlineDataFragment",
  "name": "AccessPoliciesTable_accessPolicy"
};

(node as any).hash = "f793fdeb82d9d17f4d462d7a525c7d14";

export default node;
