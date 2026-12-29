/**
 * @generated SignedSource<<6fb1379aa795cd604593797e8f257716>>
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
    readonly projects: {
      readonly edges: ReadonlyArray<{
        readonly node: {
          readonly id: string;
        };
      }>;
      readonly pageInfo: {
        readonly hasNextPage: boolean;
      };
    };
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
  "name": "id",
  "storageKey": null
},
v1 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v2 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
},
v3 = [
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
      (v0/*:: as any*/),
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
              (v1/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxCount",
            "abstractKey": null
          },
          {
            "kind": "InlineFragment",
            "selections": [
              (v2/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxDays",
            "abstractKey": null
          },
          {
            "kind": "InlineFragment",
            "selections": [
              (v2/*:: as any*/),
              (v1/*:: as any*/)
            ],
            "type": "TraceRetentionRuleMaxDaysOrCount",
            "abstractKey": null
          }
        ],
        "storageKey": null
      },
      {
        "alias": null,
        "args": [
          {
            "kind": "Literal",
            "name": "first",
            "value": 1000
          }
        ],
        "concreteType": "ProjectConnection",
        "kind": "LinkedField",
        "name": "projects",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "PageInfo",
            "kind": "LinkedField",
            "name": "pageInfo",
            "plural": false,
            "selections": [
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "hasNextPage",
                "storageKey": null
              }
            ],
            "storageKey": null
          },
          {
            "alias": null,
            "args": null,
            "concreteType": "ProjectEdge",
            "kind": "LinkedField",
            "name": "edges",
            "plural": true,
            "selections": [
              {
                "alias": null,
                "args": null,
                "concreteType": "Project",
                "kind": "LinkedField",
                "name": "node",
                "plural": false,
                "selections": [
                  (v0/*:: as any*/)
                ],
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projects(first:1000)"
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
    "selections": (v3/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "DefaultRetentionOverviewCardQuery",
    "selections": (v3/*:: as any*/)
  },
  "params": {
    "cacheID": "37fd902c590c96b0000326c6a1640578",
    "id": null,
    "metadata": {},
    "name": "DefaultRetentionOverviewCardQuery",
    "operationKind": "query",
    "text": "query DefaultRetentionOverviewCardQuery {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n  defaultProjectTraceRetentionPolicy {\n    id\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n    projects(first: 1000) {\n      pageInfo {\n        hasNextPage\n      }\n      edges {\n        node {\n          id\n        }\n      }\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "939073deae7df41258e240ae719e9c0a";

export default node;
