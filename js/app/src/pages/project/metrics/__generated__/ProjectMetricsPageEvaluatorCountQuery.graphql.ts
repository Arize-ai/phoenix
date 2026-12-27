/**
 * @generated SignedSource<<17a9d353d438607eabb46a7e0a1af18c>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type ProjectMetricsPageEvaluatorCountQuery$variables = {
  projectId: string;
};
export type ProjectMetricsPageEvaluatorCountQuery$data = {
  readonly project: {
    readonly evaluatorCount?: number;
  };
};
export type ProjectMetricsPageEvaluatorCountQuery = {
  response: ProjectMetricsPageEvaluatorCountQuery$data;
  variables: ProjectMetricsPageEvaluatorCountQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "projectId"
  }
],
v1 = [
  {
    "kind": "Variable",
    "name": "id",
    "variableName": "projectId"
  }
],
v2 = {
  "kind": "InlineFragment",
  "selections": [
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "evaluatorCount",
      "storageKey": null
    }
  ],
  "type": "Project",
  "abstractKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "ProjectMetricsPageEvaluatorCountQuery",
    "selections": [
      {
        "alias": "project",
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
    "name": "ProjectMetricsPageEvaluatorCountQuery",
    "selections": [
      {
        "alias": "project",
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
    "cacheID": "bc53629d51aa21d6f7c5b1bcf934e6f5",
    "id": null,
    "metadata": {},
    "name": "ProjectMetricsPageEvaluatorCountQuery",
    "operationKind": "query",
    "text": "query ProjectMetricsPageEvaluatorCountQuery(\n  $projectId: ID!\n) {\n  project: node(id: $projectId) {\n    __typename\n    ... on Project {\n      evaluatorCount\n    }\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "baff69be2b3646ffa2c645ebe0dbba2c";

export default node;
