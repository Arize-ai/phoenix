/**
 * @generated SignedSource<<bb22eba1804dd2c056959a7794fef24e>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type OAuth2ConsentPageQuery$variables = {
  clientId: string;
  hasClientId: boolean;
};
export type OAuth2ConsentPageQuery$data = {
  readonly oauth2ClientName?: string | null;
  readonly viewer: {
    readonly email: string | null;
    readonly username: string;
  } | null;
};
export type OAuth2ConsentPageQuery = {
  response: OAuth2ConsentPageQuery$data;
  variables: OAuth2ConsentPageQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "clientId"
  },
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "hasClientId"
  }
],
v1 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "email",
  "storageKey": null
},
v2 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "username",
  "storageKey": null
},
v3 = {
  "condition": "hasClientId",
  "kind": "Condition",
  "passingValue": true,
  "selections": [
    {
      "alias": null,
      "args": [
        {
          "kind": "Variable",
          "name": "clientId",
          "variableName": "clientId"
        }
      ],
      "kind": "ScalarField",
      "name": "oauth2ClientName",
      "storageKey": null
    }
  ]
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "OAuth2ConsentPageQuery",
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "User",
        "kind": "LinkedField",
        "name": "viewer",
        "plural": false,
        "selections": [
          (v1/*:: as any*/),
          (v2/*:: as any*/)
        ],
        "storageKey": null
      },
      (v3/*:: as any*/)
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "OAuth2ConsentPageQuery",
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "User",
        "kind": "LinkedField",
        "name": "viewer",
        "plural": false,
        "selections": [
          (v1/*:: as any*/),
          (v2/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "kind": "ScalarField",
            "name": "id",
            "storageKey": null
          }
        ],
        "storageKey": null
      },
      (v3/*:: as any*/)
    ]
  },
  "params": {
    "cacheID": "0800183b56030efc9fb9cb2283f45a7f",
    "id": null,
    "metadata": {},
    "name": "OAuth2ConsentPageQuery",
    "operationKind": "query",
    "text": "query OAuth2ConsentPageQuery(\n  $clientId: String!\n  $hasClientId: Boolean!\n) {\n  viewer {\n    email\n    username\n    id\n  }\n  oauth2ClientName(clientId: $clientId) @include(if: $hasClientId)\n}\n"
  }
};
})();

(node as any).hash = "0503cb455007f1862dbac6cbf994d03c";

export default node;
