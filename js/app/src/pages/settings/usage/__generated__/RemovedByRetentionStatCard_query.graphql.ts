/**
 * @generated SignedSource<<3f7ad611d356f662585674a0156c3ff4>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type RemovedByRetentionStatCard_query$data = {
  readonly numSpansRemovedByRetention: number;
  readonly " $fragmentType": "RemovedByRetentionStatCard_query";
};
export type RemovedByRetentionStatCard_query$key = {
  readonly " $data"?: RemovedByRetentionStatCard_query$data;
  readonly " $fragmentSpreads": FragmentRefs<"RemovedByRetentionStatCard_query">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [
    {
      "defaultValue": null,
      "kind": "LocalArgument",
      "name": "timeRange"
    }
  ],
  "kind": "Fragment",
  "metadata": null,
  "name": "RemovedByRetentionStatCard_query",
  "selections": [
    {
      "alias": null,
      "args": [
        {
          "kind": "Variable",
          "name": "timeRange",
          "variableName": "timeRange"
        }
      ],
      "kind": "ScalarField",
      "name": "numSpansRemovedByRetention",
      "storageKey": null
    }
  ],
  "type": "Query",
  "abstractKey": null
};

(node as any).hash = "9ec53fa9546800c789c6b47a4c4c28bc";

export default node;
