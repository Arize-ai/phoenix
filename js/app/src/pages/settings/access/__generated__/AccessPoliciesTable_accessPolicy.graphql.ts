/**
 * @generated SignedSource<<ec7b34e8c069e8b785f59cc72899ad26>>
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

(node as any).hash = "d8b5fec26e5ab7ac891cc4e8546296c4";

export default node;
