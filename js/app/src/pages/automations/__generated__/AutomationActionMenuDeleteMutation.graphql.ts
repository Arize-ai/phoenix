/**
 * @generated SignedSource<<4b47f09e30ae4b06b87e96ceecd8a18d>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DeleteAutomationInput = {
  id: string;
};
export type AutomationActionMenuDeleteMutation$variables = {
  connections: ReadonlyArray<string>;
  input: DeleteAutomationInput;
};
export type AutomationActionMenuDeleteMutation$data = {
  readonly deleteAutomation: {
    readonly deletedAutomationId: string;
  };
};
export type AutomationActionMenuDeleteMutation = {
  response: AutomationActionMenuDeleteMutation$data;
  variables: AutomationActionMenuDeleteMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "connections"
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
  "name": "deletedAutomationId",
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
    "name": "AutomationActionMenuDeleteMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteAutomationMutationPayload",
        "kind": "LinkedField",
        "name": "deleteAutomation",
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
    "name": "AutomationActionMenuDeleteMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteAutomationMutationPayload",
        "kind": "LinkedField",
        "name": "deleteAutomation",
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
            "name": "deletedAutomationId",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connections"
              }
            ]
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "7e2c3b733b070f9d22e311b48690184d",
    "id": null,
    "metadata": {},
    "name": "AutomationActionMenuDeleteMutation",
    "operationKind": "mutation",
    "text": "mutation AutomationActionMenuDeleteMutation(\n  $input: DeleteAutomationInput!\n) {\n  deleteAutomation(input: $input) {\n    deletedAutomationId\n  }\n}\n"
  }
};
})();

(node as any).hash = "3834d452119251565d1674c50894fb74";

export default node;
