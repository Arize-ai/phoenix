/**
 * @generated SignedSource<<4db7dffcdad663d5c7f0c6738b209442>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type dashboardsLoaderRememberedProjectQuery$variables = {
  id: string;
};
export type dashboardsLoaderRememberedProjectQuery$data = {
  readonly node: {
    readonly __typename: string;
    readonly id: string;
  };
};
export type dashboardsLoaderRememberedProjectQuery = {
  response: dashboardsLoaderRememberedProjectQuery$data;
  variables: dashboardsLoaderRememberedProjectQuery$variables;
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
    "name": "dashboardsLoaderRememberedProjectQuery",
    "selections": (v1/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "dashboardsLoaderRememberedProjectQuery",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "07deb92cdbd33ca84619054a374ccb28",
    "id": null,
    "metadata": {},
    "name": "dashboardsLoaderRememberedProjectQuery",
    "operationKind": "query",
    "text": "query dashboardsLoaderRememberedProjectQuery(\n  $id: ID!\n) {\n  node(id: $id) {\n    __typename\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "333d5c69e1ae0f49a882bbf7d2d1640a";

export default node;
