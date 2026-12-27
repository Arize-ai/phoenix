/**
 * @generated SignedSource<<7431e261fe9de1eb3c6cfe97991f8d65>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type TimeRange = {
  end?: string | null;
  start?: string | null;
};
export type ServerEvaluationChartsEvaluatorShareQuery$variables = {
  timeRange: TimeRange;
};
export type ServerEvaluationChartsEvaluatorShareQuery$data = {
  readonly evaluationActivity: {
    readonly groups: ReadonlyArray<{
      readonly cost: number | null;
      readonly evaluatedCount: number;
      readonly evaluationSeconds: number | null;
      readonly failedCount: number;
      readonly project: {
        readonly name: string;
      };
      readonly projectEvaluator: {
        readonly id: string;
        readonly name: string;
      } | null;
    }>;
  };
};
export type ServerEvaluationChartsEvaluatorShareQuery = {
  response: ServerEvaluationChartsEvaluatorShareQuery$data;
  variables: ServerEvaluationChartsEvaluatorShareQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "timeRange"
  }
],
v1 = [
  {
    "kind": "Literal",
    "name": "groupBy",
    "value": "PROJECT_EVALUATOR"
  },
  {
    "kind": "Variable",
    "name": "timeRange",
    "variableName": "timeRange"
  }
],
v2 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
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
  "concreteType": "ProjectEvaluator",
  "kind": "LinkedField",
  "name": "projectEvaluator",
  "plural": false,
  "selections": [
    (v3/*:: as any*/),
    (v2/*:: as any*/)
  ],
  "storageKey": null
},
v5 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "evaluatedCount",
  "storageKey": null
},
v6 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "failedCount",
  "storageKey": null
},
v7 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "cost",
  "storageKey": null
},
v8 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "evaluationSeconds",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "ServerEvaluationChartsEvaluatorShareQuery",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "EvaluationActivity",
        "kind": "LinkedField",
        "name": "evaluationActivity",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "EvaluationActivityGroup",
            "kind": "LinkedField",
            "name": "groups",
            "plural": true,
            "selections": [
              {
                "alias": null,
                "args": null,
                "concreteType": "Project",
                "kind": "LinkedField",
                "name": "project",
                "plural": false,
                "selections": [
                  (v2/*:: as any*/)
                ],
                "storageKey": null
              },
              (v4/*:: as any*/),
              (v5/*:: as any*/),
              (v6/*:: as any*/),
              (v7/*:: as any*/),
              (v8/*:: as any*/)
            ],
            "storageKey": null
          }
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
    "name": "ServerEvaluationChartsEvaluatorShareQuery",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "EvaluationActivity",
        "kind": "LinkedField",
        "name": "evaluationActivity",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "EvaluationActivityGroup",
            "kind": "LinkedField",
            "name": "groups",
            "plural": true,
            "selections": [
              {
                "alias": null,
                "args": null,
                "concreteType": "Project",
                "kind": "LinkedField",
                "name": "project",
                "plural": false,
                "selections": [
                  (v2/*:: as any*/),
                  (v3/*:: as any*/)
                ],
                "storageKey": null
              },
              (v4/*:: as any*/),
              (v5/*:: as any*/),
              (v6/*:: as any*/),
              (v7/*:: as any*/),
              (v8/*:: as any*/),
              (v3/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "32dc79111442811166175bd4ac3162b3",
    "id": null,
    "metadata": {},
    "name": "ServerEvaluationChartsEvaluatorShareQuery",
    "operationKind": "query",
    "text": "query ServerEvaluationChartsEvaluatorShareQuery(\n  $timeRange: TimeRange!\n) {\n  evaluationActivity(timeRange: $timeRange, groupBy: PROJECT_EVALUATOR) {\n    groups {\n      project {\n        name\n        id\n      }\n      projectEvaluator {\n        id\n        name\n      }\n      evaluatedCount\n      failedCount\n      cost\n      evaluationSeconds\n      id\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "37ea9ac42f086edf92c5a25deeeb1cde";

export default node;
