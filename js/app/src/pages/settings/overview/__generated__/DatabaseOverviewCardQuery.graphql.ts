/**
 * @generated SignedSource<<7c7f3dc1262bcd4acc93939551acf2f7>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DatabaseOverviewCardQuery$variables = Record<PropertyKey, never>;
export type DatabaseOverviewCardQuery$data = {
  readonly dbStorageCapacityBytes: number | null;
  readonly dbTableStats: ReadonlyArray<{
    readonly numBytes: number;
  }>;
};
export type DatabaseOverviewCardQuery = {
  response: DatabaseOverviewCardQuery$data;
  variables: DatabaseOverviewCardQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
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
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "DatabaseOverviewCardQuery",
    "selections": (v0/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "DatabaseOverviewCardQuery",
    "selections": (v0/*:: as any*/)
  },
  "params": {
    "cacheID": "21b3b2f6932a4e13ec22aaf8f6b3cf62",
    "id": null,
    "metadata": {},
    "name": "DatabaseOverviewCardQuery",
    "operationKind": "query",
    "text": "query DatabaseOverviewCardQuery {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n}\n"
  }
};
})();

(node as any).hash = "edb37163dbee4d31965f2504d5d5ac4b";

export default node;
