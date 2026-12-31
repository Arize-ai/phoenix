/**
 * @generated SignedSource<<136423015f463ac0457ef8a250492b91>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type DeleteUserGroupInput = {
  id: string;
};
export type UserGroupDialogsDeleteMutation$variables = {
  connections: ReadonlyArray<string>;
  input: DeleteUserGroupInput;
};
export type UserGroupDialogsDeleteMutation$data = {
  readonly deleteUserGroup: {
    readonly id: string;
  };
};
export type UserGroupDialogsDeleteMutation = {
  response: UserGroupDialogsDeleteMutation$data;
  variables: UserGroupDialogsDeleteMutation$variables;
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
  "name": "id",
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
    "name": "UserGroupDialogsDeleteMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteUserGroupPayload",
        "kind": "LinkedField",
        "name": "deleteUserGroup",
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
    "name": "UserGroupDialogsDeleteMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "DeleteUserGroupPayload",
        "kind": "LinkedField",
        "name": "deleteUserGroup",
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
            "name": "id",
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
    "cacheID": "f0681bba36acc5e3b6b35aa97e81021c",
    "id": null,
    "metadata": {},
    "name": "UserGroupDialogsDeleteMutation",
    "operationKind": "mutation",
    "text": "mutation UserGroupDialogsDeleteMutation(\n  $input: DeleteUserGroupInput!\n) {\n  deleteUserGroup(input: $input) {\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "a69acb97401927076766327ab9bc063a";

export default node;
