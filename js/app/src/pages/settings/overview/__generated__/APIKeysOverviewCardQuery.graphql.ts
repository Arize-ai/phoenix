/**
 * @generated SignedSource<<f1ea8ff070cf40f1b3b50380c0a71573>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type APIKeysOverviewCardQuery$variables = Record<PropertyKey, never>;
export type APIKeysOverviewCardQuery$data = {
  readonly systemApiKeyCount: number;
  readonly userApiKeyCount: number;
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
    "name": "systemApiKeyCount",
    "storageKey": null
  },
  {
    "alias": null,
    "args": null,
    "kind": "ScalarField",
    "name": "userApiKeyCount",
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "APIKeysOverviewCardQuery",
    "selections": (v0/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "APIKeysOverviewCardQuery",
    "selections": (v0/*:: as any*/)
  },
  "params": {
    "cacheID": "28dc253182da658863480be106980bc0",
    "id": null,
    "metadata": {},
    "name": "APIKeysOverviewCardQuery",
    "operationKind": "query",
    "text": "query APIKeysOverviewCardQuery {\n  systemApiKeyCount\n  userApiKeyCount\n}\n"
  }
};
})();

(node as any).hash = "65bc116e38834f2a22709184bc45a0f2";

export default node;
