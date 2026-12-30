/**
 * @generated SignedSource<<07e641cea98d8bfab5c8b5519b2c815f>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DefaultRetentionOverviewCardQuery$variables = Record<PropertyKey, never>;
export type DefaultRetentionOverviewCardQuery$data = {
  readonly dbStorageCapacityBytes: number | null;
  readonly dbTableStats: ReadonlyArray<{
    readonly numBytes: number;
  }>;
  readonly defaultProjectTraceRetentionPolicy: {
    readonly id: string;
    readonly projectCount: number;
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
};
export type DefaultRetentionOverviewCardQuery = {
  response: DefaultRetentionOverviewCardQuery$data;
  variables: DefaultRetentionOverviewCardQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v1 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
},
v2 = [
  {
    "alias": null,
    "args": null,
    "concreteType": "DbTableStats",
    "kind": "LinkedField",
    "name": "dbTableStats",
    "plural": true,
    "selections": [
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "numBytes",
        "storageKey": null
      }
    ],
    "storageKey": null
  },
  {
    "alias": null,
    "args": null,
    "kind": "ScalarField",
    "name": "dbStorageCapacityBytes",
    "storageKey": null
  },
  {
    "alias": null,
    "args": null,
    "concreteType": "ProjectTraceRetentionPolicy",
    "kind": "LinkedField",
    "name": "defaultProjectTraceRetentionPolicy",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "id",
        "storageKey": null
      },
      {
        "alias": null,
        "args": null,
        "concreteType": null,
        "kind": "LinkedField",
        "name": "rule",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "kind": "ScalarField",
            "name": "__typename",
            "storageKey": null
          },
          {
            "kind": "InlineFragment",
            "selections": [
              (v0/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxCount",
            "abstractKey": null
          },
          {
            "kind": "InlineFragment",
            "selections": [
              (v1/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxDays",
            "abstractKey": null
          },
          {
            "kind": "InlineFragment",
            "selections": [
              (v1/*:: as any*/),
              (v0/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxDaysOrCount",
            "abstractKey": null
          }
        ],
        "storageKey": null
      },
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "projectCount",
        "storageKey": null
      }
    ],
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "DefaultRetentionOverviewCardQuery",
    "selections": (v2/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "DefaultRetentionOverviewCardQuery",
    "selections": (v2/*:: as any*/)
  },
  "params": {
    "cacheID": "82ab565d87a473645adab3c0b66c06db",
    "id": null,
    "metadata": {},
    "name": "DefaultRetentionOverviewCardQuery",
    "operationKind": "query",
    "text": "query DefaultRetentionOverviewCardQuery {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n  defaultProjectTraceRetentionPolicy {\n    id\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n    projectCount\n  }\n}\n"
  }
};
})();

(node as any).hash = "8f203261a5b4af14fb2817519e1164ac";

export default node;
