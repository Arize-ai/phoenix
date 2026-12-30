/**
 * @generated SignedSource<<133c65e7b8b927b356c83808db711918>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type APIKeysOverviewCardQuery$variables = Record<PropertyKey, never>;
export type APIKeysOverviewCardQuery$data = {
  readonly systemApiKeys: ReadonlyArray<{
    readonly id: string;
  }>;
  readonly userApiKeys: ReadonlyArray<{
    readonly id: string;
  }>;
};
export type APIKeysOverviewCardQuery = {
  response: APIKeysOverviewCardQuery$data;
  variables: APIKeysOverviewCardQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "alias": null,
    "args": null,
    "kind": "ScalarField",
    "name": "id",
    "storageKey": null
  }
],
v1 = [
  {
    "alias": null,
    "args": null,
    "concreteType": "SystemApiKey",
    "kind": "LinkedField",
    "name": "systemApiKeys",
    "plural": true,
    "selections": (v0/*:: as any*/),
    "storageKey": null
  },
  {
    "alias": null,
    "args": null,
    "concreteType": "UserApiKey",
    "kind": "LinkedField",
    "name": "userApiKeys",
    "plural": true,
    "selections": (v0/*:: as any*/),
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "APIKeysOverviewCardQuery",
    "selections": (v1/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "APIKeysOverviewCardQuery",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "3f515784a2d6f26b2ab42b6ec0c5e45b",
    "id": null,
    "metadata": {},
    "name": "APIKeysOverviewCardQuery",
    "operationKind": "query",
    "text": "query APIKeysOverviewCardQuery {\n  systemApiKeys {\n    id\n  }\n  userApiKeys {\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "41bae4e353b339718f56313b82112584";

export default node;
