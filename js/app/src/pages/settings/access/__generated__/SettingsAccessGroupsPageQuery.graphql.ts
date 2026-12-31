/**
 * @generated SignedSource<<1d6971ab08f03066761f569d11fe216c>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type SettingsAccessGroupsPageQuery$variables = Record<PropertyKey, never>;
export type SettingsAccessGroupsPageQuery$data = {
  readonly userGroups: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly accessPolicyCount: number;
        readonly displayName: string | null;
        readonly groupKey: string;
        readonly id: string;
        readonly memberCount: number;
        readonly provider: string;
      };
    }>;
  };
};
export type SettingsAccessGroupsPageQuery = {
  response: SettingsAccessGroupsPageQuery$data;
  variables: SettingsAccessGroupsPageQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "alias": null,
    "args": [
      {
        "kind": "Literal",
        "name": "first",
        "value": 1000
      }
    ],
    "concreteType": "UserGroupConnection",
    "kind": "LinkedField",
    "name": "userGroups",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "UserGroupEdge",
        "kind": "LinkedField",
        "name": "edges",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "UserGroup",
            "kind": "LinkedField",
            "name": "node",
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
                "kind": "ScalarField",
                "name": "groupKey",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "displayName",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "provider",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "memberCount",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "accessPolicyCount",
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "storageKey": "userGroups(first:1000)"
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "SettingsAccessGroupsPageQuery",
    "selections": (v0/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "SettingsAccessGroupsPageQuery",
    "selections": (v0/*:: as any*/)
  },
  "params": {
    "cacheID": "084468c645c0673b7b5bd66e770ead85",
    "id": null,
    "metadata": {},
    "name": "SettingsAccessGroupsPageQuery",
    "operationKind": "query",
    "text": "query SettingsAccessGroupsPageQuery {\n  userGroups(first: 1000) {\n    edges {\n      node {\n        id\n        groupKey\n        displayName\n        provider\n        memberCount\n        accessPolicyCount\n      }\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "24f3d3315eb9285e08d131369cb00c44";

export default node;
