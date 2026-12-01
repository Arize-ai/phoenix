/**
 * @generated SignedSource<<590ad240703bcb990217c66f6f27b640>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DashboardsPageLastSelectedProjectQuery$variables = {
  id: string;
};
export type DashboardsPageLastSelectedProjectQuery$data = {
  readonly node: {
    readonly __typename: string;
    readonly id: string;
  };
};
export type DashboardsPageLastSelectedProjectQuery = {
  response: DashboardsPageLastSelectedProjectQuery$data;
  variables: DashboardsPageLastSelectedProjectQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "id"
  }
],
v1 = [
  {
    "alias": null,
    "args": [
      {
        "kind": "Variable",
        "name": "id",
        "variableName": "id"
      }
    ],
    "concreteType": null,
    "kind": "LinkedField",
    "name": "node",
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
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "id",
        "storageKey": null
      }
    ],
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "DashboardsPageLastSelectedProjectQuery",
    "selections": (v1/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "DashboardsPageLastSelectedProjectQuery",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "0fea11bd3427180417735bf6e1965f54",
    "id": null,
    "metadata": {},
    "name": "DashboardsPageLastSelectedProjectQuery",
    "operationKind": "query",
    "text": "query DashboardsPageLastSelectedProjectQuery(\n  $id: ID!\n) {\n  node(id: $id) {\n    __typename\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "a72f0ca78124c53dc24839facdc4242a";

export default node;
