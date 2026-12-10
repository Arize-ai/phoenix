/**
 * @generated SignedSource<<77b2bec66e9bc892bccb470d349fa347>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DecisionVersionSelectorLabelQuery$variables = {
  versionId: string;
};
export type DecisionVersionSelectorLabelQuery$data = {
  readonly version: {
    readonly sequenceNumber?: number;
  };
};
export type DecisionVersionSelectorLabelQuery = {
  response: DecisionVersionSelectorLabelQuery$data;
  variables: DecisionVersionSelectorLabelQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "versionId"
  }
],
v1 = [
  {
    "kind": "Variable",
    "name": "id",
    "variableName": "versionId"
  }
],
v2 = {
  "kind": "InlineFragment",
  "selections": [
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "sequenceNumber",
      "storageKey": null
    }
  ],
  "type": "DecisionVersion",
  "abstractKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "DecisionVersionSelectorLabelQuery",
    "selections": [
      {
        "alias": "version",
        "args": (v1/*:: as any*/),
        "concreteType": null,
        "kind": "LinkedField",
        "name": "node",
        "plural": false,
        "selections": [
          (v2/*:: as any*/)
        ],
        "storageKey": null
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "DecisionVersionSelectorLabelQuery",
    "selections": [
      {
        "alias": "version",
        "args": (v1/*:: as any*/),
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
      }
    ]
  },
  "params": {
    "cacheID": "ebeb46d0f4524dcaeb0601a322772539",
    "id": null,
    "metadata": {},
    "name": "DecisionVersionSelectorLabelQuery",
    "operationKind": "query",
    "text": "query DecisionVersionSelectorLabelQuery(\n  $versionId: ID!\n) {\n  version: node(id: $versionId) {\n    __typename\n    ... on DecisionVersion {\n      sequenceNumber\n    }\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "f0c8957c68a9e1b5a3bc7565b289ec37";

export default node;
