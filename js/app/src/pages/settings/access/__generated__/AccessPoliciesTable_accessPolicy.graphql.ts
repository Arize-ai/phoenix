/**
 * @generated SignedSource<<6f7794ee933698b836401eaa2fc5810f>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type AccessPoliciesTable_accessPolicy$data = {
  readonly conditions: ReadonlyArray<{
    readonly resourceAttributeKey: string;
  }>;
  readonly description: string | null;
  readonly id: string;
  readonly name: string | null;
  readonly permissionSet: {
    readonly name: string;
  };
  readonly project: {
    readonly gradientEndColor: string;
    readonly gradientStartColor: string;
    readonly id: string;
    readonly name: string;
  } | null;
  readonly subject: {
    readonly __typename: "User";
    readonly username: string;
  } | {
    readonly __typename: "UserGroup";
    readonly displayName: string | null;
    readonly groupKey: string;
  } | {
    readonly __typename: "UserRole";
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

(node as any).hash = "5ab5559c07f4636100529bb6adab252a";

export default node;
