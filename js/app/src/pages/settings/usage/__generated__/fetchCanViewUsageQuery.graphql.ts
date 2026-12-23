/**
 * @generated SignedSource<<528eebd5984dda0d4b67bf7fa6e6d25a>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type fetchCanViewUsageQuery$variables = Record<PropertyKey, never>;
export type fetchCanViewUsageQuery$data = {
  readonly viewer: {
    readonly id: string;
    readonly role: {
      readonly name: string;
    };
  } | null;
};
export type fetchCanViewUsageQuery = {
  response: fetchCanViewUsageQuery$data;
  variables: fetchCanViewUsageQuery$variables;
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
  "name": "name",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "fetchCanViewUsageQuery",
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "User",
        "kind": "LinkedField",
        "name": "viewer",
        "plural": false,
        "selections": [
          (v0/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "concreteType": "UserRole",
            "kind": "LinkedField",
            "name": "role",
            "plural": false,
            "selections": [
              (v1/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "fetchCanViewUsageQuery",
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "User",
        "kind": "LinkedField",
        "name": "viewer",
        "plural": false,
        "selections": [
          (v0/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "concreteType": "UserRole",
            "kind": "LinkedField",
            "name": "role",
            "plural": false,
            "selections": [
              (v1/*:: as any*/),
              (v0/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "5d78744c915bcdb7454b46223317d051",
    "id": null,
    "metadata": {},
    "name": "fetchCanViewUsageQuery",
    "operationKind": "query",
    "text": "query fetchCanViewUsageQuery {\n  viewer {\n    id\n    role {\n      name\n      id\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "0a4b4f81c5679a4bfe186b35454a1d65";

export default node;
