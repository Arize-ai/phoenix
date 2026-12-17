/**
 * @generated SignedSource<<3b661cbb662a67594fc81cf7c08d1799>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type newAutomationLoaderQuery$variables = Record<PropertyKey, never>;
export type newAutomationLoaderQuery$data = {
  readonly " $fragmentSpreads": FragmentRefs<"AutomationProjectOptions_projects">;
};
export type newAutomationLoaderQuery = {
  response: newAutomationLoaderQuery$data;
  variables: newAutomationLoaderQuery$variables;
};

const node: ConcreteRequest = {
  "fragment": {
    "argumentDefinitions": [],
    "kind": "Fragment",
    "metadata": null,
    "name": "newAutomationLoaderQuery",
    "selections": [
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "AutomationProjectOptions_projects"
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [],
    "kind": "Operation",
    "name": "newAutomationLoaderQuery",
    "selections": [
      {
        "alias": null,
        "args": [
          {
            "kind": "Literal",
            "name": "first",
            "value": 1000
          }
        ],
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
                "selections": [
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "id",
                    "storageKey": null
                  },
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "name",
                    "storageKey": null
                  }
                ],
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projects(first:1000)"
      }
    ]
  },
  "params": {
    "cacheID": "84c7e144cef3548cac4cd31e38144cf7",
    "id": null,
    "metadata": {},
    "name": "newAutomationLoaderQuery",
    "operationKind": "query",
    "text": "query newAutomationLoaderQuery {\n  ...AutomationProjectOptions_projects\n}\n\nfragment AutomationProjectOptions_projects on Query {\n  projects(first: 1000) {\n    edges {\n      node {\n        id\n        name\n      }\n    }\n  }\n}\n"
  }
};

(node as any).hash = "b05db462cccbe04fb9354cb655cc7216";

export default node;
