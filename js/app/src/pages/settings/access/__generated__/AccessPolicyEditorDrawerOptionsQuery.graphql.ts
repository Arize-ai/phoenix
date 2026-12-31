/**
 * @generated SignedSource<<12d1db06bc9d09661cb6f50a5cdaeda1>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type AccessPermission = "MANAGE_ACCESS" | "READ" | "WRITE";
export type AccessPolicyEditorDrawerOptionsQuery$variables = Record<PropertyKey, never>;
export type AccessPolicyEditorDrawerOptionsQuery$data = {
  readonly permissionSets: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly id: string;
        readonly name: string;
        readonly permissions: ReadonlyArray<AccessPermission>;
      };
    }>;
  };
  readonly projectCount: number;
  readonly projects: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly id: string;
        readonly name: string;
      };
    }>;
  };
  readonly userGroups: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly displayName: string | null;
        readonly groupKey: string;
        readonly id: string;
        readonly memberCount: number;
      };
    }>;
  };
  readonly userRoles: ReadonlyArray<{
    readonly id: string;
    readonly name: string;
  }>;
  readonly users: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly email: string | null;
        readonly id: string;
        readonly profilePictureUrl: string | null;
        readonly role: {
          readonly id: string;
        };
        readonly username: string;
      };
    }>;
  };
};
export type AccessPolicyEditorDrawerOptionsQuery = {
  response: AccessPolicyEditorDrawerOptionsQuery$data;
  variables: AccessPolicyEditorDrawerOptionsQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "kind": "Literal",
    "name": "first",
    "value": 1000
  }
],
v1 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "id",
  "storageKey": null
},
v2 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
v3 = [
  (v1/*:: as any*/),
  (v2/*:: as any*/)
],
v4 = [
  {
    "alias": null,
    "args": (v0/*:: as any*/),
    "concreteType": "PermissionSetConnection",
    "kind": "LinkedField",
    "name": "permissionSets",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "PermissionSetEdge",
        "kind": "LinkedField",
        "name": "edges",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "PermissionSet",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              (v1/*:: as any*/),
              (v2/*:: as any*/),
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "permissions",
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "storageKey": "permissionSets(first:1000)"
  },
  {
    "alias": null,
    "args": null,
    "concreteType": "UserRole",
    "kind": "LinkedField",
    "name": "userRoles",
    "plural": true,
    "selections": (v3/*:: as any*/),
    "storageKey": null
  },
  {
    "alias": null,
    "args": (v0/*:: as any*/),
    "concreteType": "UserConnection",
    "kind": "LinkedField",
    "name": "users",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "UserEdge",
        "kind": "LinkedField",
        "name": "edges",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "User",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              (v1/*:: as any*/),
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
                "name": "email",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "profilePictureUrl",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "concreteType": "UserRole",
                "kind": "LinkedField",
                "name": "role",
                "plural": false,
                "selections": [
                  (v1/*:: as any*/)
                ],
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "storageKey": "users(first:1000)"
  },
  {
    "alias": null,
    "args": (v0/*:: as any*/),
    "concreteType": "UserGroupConnection",
    "kind": "LinkedField",
    "name": "userGroups",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "UserGroupEdge",
        "kind": "LinkedField",
        "name": "edges",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "UserGroup",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              (v1/*:: as any*/),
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
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "storageKey": "userGroups(first:1000)"
  },
  {
    "alias": null,
    "args": (v0/*:: as any*/),
    "concreteType": "ProjectConnection",
    "kind": "LinkedField",
    "name": "projects",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "ProjectEdge",
        "kind": "LinkedField",
        "name": "edges",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "Project",
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": (v3/*:: as any*/),
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ],
    "storageKey": "projects(first:1000)"
  },
  {
    "alias": null,
    "args": null,
    "kind": "ScalarField",
    "name": "projectCount",
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "AccessPolicyEditorDrawerOptionsQuery",
    "selections": (v4/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "AccessPolicyEditorDrawerOptionsQuery",
    "selections": (v4/*:: as any*/)
  },
  "params": {
    "cacheID": "5f273b382c279265f7864d5935338ae4",
    "id": null,
    "metadata": {},
    "name": "AccessPolicyEditorDrawerOptionsQuery",
    "operationKind": "query",
    "text": "query AccessPolicyEditorDrawerOptionsQuery {\n  permissionSets(first: 1000) {\n    edges {\n      node {\n        id\n        name\n        permissions\n      }\n    }\n  }\n  userRoles {\n    id\n    name\n  }\n  users(first: 1000) {\n    edges {\n      node {\n        id\n        username\n        email\n        profilePictureUrl\n        role {\n          id\n        }\n      }\n    }\n  }\n  userGroups(first: 1000) {\n    edges {\n      node {\n        id\n        groupKey\n        displayName\n        memberCount\n      }\n    }\n  }\n  projects(first: 1000) {\n    edges {\n      node {\n        id\n        name\n      }\n    }\n  }\n  projectCount\n}\n"
  }
};
})();

(node as any).hash = "c137f8f74e3cb9c5a797d0d52d6fdeda";

export default node;
