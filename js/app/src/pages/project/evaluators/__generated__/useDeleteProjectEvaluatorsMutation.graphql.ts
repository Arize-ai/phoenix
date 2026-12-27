/**
 * @generated SignedSource<<ae0fe50a0a8882674f86228732cf3990>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DeleteProjectEvaluatorsInput = {
  deleteAssociatedPromptOrDecision?: boolean;
  projectEvaluatorIds: ReadonlyArray<string>;
};
export type useDeleteProjectEvaluatorsMutation$variables = {
  connectionIds: ReadonlyArray<string>;
  input: DeleteProjectEvaluatorsInput;
};
export type useDeleteProjectEvaluatorsMutation$data = {
  readonly deleteProjectEvaluators: {
    readonly projectEvaluatorIds: ReadonlyArray<string>;
  };
};
export type useDeleteProjectEvaluatorsMutation = {
  response: useDeleteProjectEvaluatorsMutation$data;
  variables: useDeleteProjectEvaluatorsMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "connectionIds"
},
v1 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "input"
},
v2 = [
  {
    "kind": "Variable",
    "name": "input",
    "variableName": "input"
  }
],
v3 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "projectEvaluatorIds",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": [
      (v0/*:: as any*/),
      (v1/*:: as any*/)
    ],
    "kind": "Fragment",
    "metadata": null,
    "name": "useDeleteProjectEvaluatorsMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteProjectEvaluatorsPayload",
        "kind": "LinkedField",
        "name": "deleteProjectEvaluators",
        "plural": false,
        "selections": [
          (v3/*:: as any*/)
        ],
        "storageKey": null
      }
    ],
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [
      (v1/*:: as any*/),
      (v0/*:: as any*/)
    ],
    "kind": "Operation",
    "name": "useDeleteProjectEvaluatorsMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteProjectEvaluatorsPayload",
        "kind": "LinkedField",
        "name": "deleteProjectEvaluators",
        "plural": false,
        "selections": [
          (v3/*:: as any*/),
          {
            "alias": null,
            "args": null,
            "filters": null,
            "handle": "deleteEdge",
            "key": "",
            "kind": "ScalarHandle",
            "name": "projectEvaluatorIds",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connectionIds"
              }
            ]
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "e61ad20b361cc2b00405efb7fda21f5c",
    "id": null,
    "metadata": {},
    "name": "useDeleteProjectEvaluatorsMutation",
    "operationKind": "mutation",
    "text": "mutation useDeleteProjectEvaluatorsMutation(\n  $input: DeleteProjectEvaluatorsInput!\n) {\n  deleteProjectEvaluators(input: $input) {\n    projectEvaluatorIds\n  }\n}\n"
  }
};
})();

(node as any).hash = "b839aa18ca9888d1f8f01cb8a44e4651";

export default node;
