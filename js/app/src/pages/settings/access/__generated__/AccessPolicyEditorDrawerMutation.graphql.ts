/**
 * @generated SignedSource<<023695c9e9a5b30a33b60ef3ace04e90>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type AccessResourceType = "PROJECTS";
export type CreateAccessPolicyInput = {
  description?: string | null;
  name?: string | null;
  permissionSetId: string;
  projectId?: string | null;
  resourceType: AccessResourceType;
  subject: AccessPolicySubjectInput;
};
export type AccessPolicySubjectInput = {
  everyone?: never;
  userGroupId?: never;
  userId: string;
  userRoleId?: never;
} | {
  everyone?: never;
  userGroupId: string;
  userId?: never;
  userRoleId?: never;
} | {
  everyone?: never;
  userGroupId?: never;
  userId?: never;
  userRoleId: string;
} | {
  everyone: boolean;
  userGroupId?: never;
  userId?: never;
  userRoleId?: never;
};
export type AccessPolicyEditorDrawerMutation$variables = {
  connections: ReadonlyArray<string>;
  input: CreateAccessPolicyInput;
};
export type AccessPolicyEditorDrawerMutation$data = {
  readonly createAccessPolicy: {
    readonly node: {
      readonly " $fragmentSpreads": FragmentRefs<"AccessPoliciesTable_accessPolicy">;
    };
  };
};
export type AccessPolicyEditorDrawerMutation = {
  response: AccessPolicyEditorDrawerMutation$data;
  variables: AccessPolicyEditorDrawerMutation$variables;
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
},
v4 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
v5 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "__typename",
  "storageKey": null
},
v6 = {
  "kind": "InlineFragment",
  "selections": [
    (v3/*:: as any*/),
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "username",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "profilePictureUrl",
      "storageKey": null
    }
  ],
  "type": "User",
  "abstractKey": null
},
v7 = [
  (v3/*:: as any*/),
  (v4/*:: as any*/)
],
v8 = {
  "kind": "InlineFragment",
  "selections": (v7/*:: as any*/),
  "type": "UserRole",
  "abstractKey": null
},
v9 = {
  "kind": "InlineFragment",
  "selections": [
    (v3/*:: as any*/),
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "groupKey",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "displayName",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "memberCount",
      "storageKey": null
    }
  ],
  "type": "UserGroup",
  "abstractKey": null
},
v10 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "permissions",
  "storageKey": null
},
v11 = {
  "alias": null,
  "args": null,
  "concreteType": "Project",
  "kind": "LinkedField",
  "name": "project",
  "plural": false,
  "selections": (v7/*:: as any*/),
  "storageKey": null
},
v12 = {
  "alias": null,
  "args": null,
  "concreteType": "AccessPolicyCondition",
  "kind": "LinkedField",
  "name": "conditions",
  "plural": true,
  "selections": [
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "resourceAttributeKey",
      "storageKey": null
    }
  ],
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
    "name": "AccessPolicyEditorDrawerMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "AccessPolicyMutationPayload",
        "kind": "LinkedField",
        "name": "createAccessPolicy",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "AccessPolicy",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              {
                "kind": "InlineDataFragmentSpread",
                "name": "AccessPoliciesTable_accessPolicy",
                "selections": [
                  (v3/*:: as any*/),
                  (v4/*:: as any*/),
                  {
                    "alias": null,
                    "args": null,
                    "concreteType": null,
                    "kind": "LinkedField",
                    "name": "subject",
                    "plural": false,
                    "selections": [
                      (v5/*:: as any*/),
                      (v6/*:: as any*/),
                      (v8/*:: as any*/),
                      (v9/*:: as any*/)
                    ],
                    "storageKey": null
                  },
                  {
                    "alias": null,
                    "args": null,
                    "concreteType": "PermissionSet",
                    "kind": "LinkedField",
                    "name": "permissionSet",
                    "plural": false,
                    "selections": [
                      (v10/*:: as any*/)
                    ],
                    "storageKey": null
                  },
                  (v11/*:: as any*/),
                  (v12/*:: as any*/)
                ],
                "args": null,
                "argumentDefinitions": []
              }
            ],
            "storageKey": null
          }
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
    "name": "AccessPolicyEditorDrawerMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "AccessPolicyMutationPayload",
        "kind": "LinkedField",
        "name": "createAccessPolicy",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "AccessPolicy",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              (v3/*:: as any*/),
              (v4/*:: as any*/),
              {
                "alias": null,
                "args": null,
                "concreteType": null,
                "kind": "LinkedField",
                "name": "subject",
                "plural": false,
                "selections": [
                  (v5/*:: as any*/),
                  (v6/*:: as any*/),
                  (v8/*:: as any*/),
                  (v9/*:: as any*/),
                  {
                    "kind": "InlineFragment",
                    "selections": [
                      (v3/*:: as any*/)
                    ],
                    "type": "Node",
                    "abstractKey": "__isNode"
                  }
                ],
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "concreteType": "PermissionSet",
                "kind": "LinkedField",
                "name": "permissionSet",
                "plural": false,
                "selections": [
                  (v10/*:: as any*/),
                  (v3/*:: as any*/)
                ],
                "storageKey": null
              },
              (v11/*:: as any*/),
              (v12/*:: as any*/)
            ],
            "storageKey": null
          },
          {
            "alias": null,
            "args": null,
            "filters": null,
            "handle": "appendNode",
            "key": "",
            "kind": "LinkedHandle",
            "name": "node",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connections"
              },
              {
                "kind": "Literal",
                "name": "edgeTypeName",
                "value": "AccessPolicyEdge"
              }
            ]
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "671a8ea71b527d92fc9ca4c51312c694",
    "id": null,
    "metadata": {},
    "name": "AccessPolicyEditorDrawerMutation",
    "operationKind": "mutation",
    "text": "mutation AccessPolicyEditorDrawerMutation(\n  $input: CreateAccessPolicyInput!\n) {\n  createAccessPolicy(input: $input) {\n    node {\n      ...AccessPoliciesTable_accessPolicy\n      id\n    }\n  }\n}\n\nfragment AccessPoliciesTable_accessPolicy on AccessPolicy {\n  id\n  name\n  subject {\n    __typename\n    ... on User {\n      id\n      username\n      profilePictureUrl\n    }\n    ... on UserRole {\n      id\n      name\n    }\n    ... on UserGroup {\n      id\n      groupKey\n      displayName\n      memberCount\n    }\n    ... on Node {\n      __isNode: __typename\n      id\n    }\n  }\n  permissionSet {\n    permissions\n    id\n  }\n  project {\n    id\n    name\n  }\n  conditions {\n    resourceAttributeKey\n  }\n}\n"
  }
};
})();

(node as any).hash = "08f8299fb5296601c64f11f96c2273c8";

export default node;
