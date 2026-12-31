/**
 * @generated SignedSource<<fe99ca5476b3df69ddaba9922028559a>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type SettingsAccessGroupsPage_userGroup$data = {
  readonly accessPolicyCount: number;
  readonly displayName: string | null;
  readonly groupKey: string;
  readonly id: string;
  readonly memberCount: number;
  readonly members: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly id: string;
        readonly profilePictureUrl: string | null;
        readonly username: string;
      };
    }>;
  };
  readonly provider: string;
  readonly " $fragmentType": "SettingsAccessGroupsPage_userGroup";
};
export type SettingsAccessGroupsPage_userGroup$key = {
  readonly " $data"?: SettingsAccessGroupsPage_userGroup$data;
  readonly " $fragmentSpreads": FragmentRefs<"SettingsAccessGroupsPage_userGroup">;
};

const node: ReaderInlineDataFragment = {
  "kind": "InlineDataFragment",
  "name": "SettingsAccessGroupsPage_userGroup"
};

(node as any).hash = "95bf073101fe43bc833468f84602b04f";

export default node;
