/**
 * @generated SignedSource<<f21f5d169a624343bc63f4231f905896>>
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
export type ProjectEvaluatorTopLabelsPanelQuery$variables = {
  annotationName: string;
  projectEvaluatorId: string;
  timeRange: TimeRange;
};
export type ProjectEvaluatorTopLabelsPanelQuery$data = {
  readonly projectEvaluator: {
    readonly distribution?: {
      readonly evaluatedCount: number;
      readonly labelCounts: ReadonlyArray<{
        readonly count: number;
        readonly isOther: boolean;
        readonly label: string;
      }> | null;
    };
  };
};
export type ProjectEvaluatorTopLabelsPanelQuery = {
  response: ProjectEvaluatorTopLabelsPanelQuery$data;
  variables: ProjectEvaluatorTopLabelsPanelQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "annotationName"
},
v1 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "projectEvaluatorId"
},
v2 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "timeRange"
},
v3 = [
  {
    "kind": "Variable",
    "name": "id",
    "variableName": "projectEvaluatorId"
  }
],
v4 = {
  "kind": "InlineFragment",
  "selections": [
    {
      "alias": null,
      "args": [
        {
          "kind": "Variable",
          "name": "annotationName",
          "variableName": "annotationName"
        },
        {
          "kind": "Variable",
          "name": "timeRange",
          "variableName": "timeRange"
        }
      ],
      "concreteType": "EvaluatorDistribution",
      "kind": "LinkedField",
      "name": "distribution",
      "plural": false,
      "selections": [
        {
          "alias": null,
          "args": null,
          "kind": "ScalarField",
          "name": "evaluatedCount",
          "storageKey": null
        },
        {
          "alias": null,
          "args": null,
          "concreteType": "EvaluatorLabelCount",
          "kind": "LinkedField",
          "name": "labelCounts",
          "plural": true,
          "selections": [
            {
              "alias": null,
              "args": null,
              "kind": "ScalarField",
              "name": "label",
              "storageKey": null
            },
            {
              "alias": null,
              "args": null,
              "kind": "ScalarField",
              "name": "isOther",
              "storageKey": null
            },
            {
              "alias": null,
              "args": null,
              "kind": "ScalarField",
              "name": "count",
              "storageKey": null
            }
          ],
          "storageKey": null
        }
      ],
      "storageKey": null
    }
  ],
  "type": "ProjectEvaluator",
  "abstractKey": null
};
return {
  "fragment": {
    "argumentDefinitions": [
      (v0/*:: as any*/),
      (v1/*:: as any*/),
      (v2/*:: as any*/)
    ],
    "kind": "Fragment",
    "metadata": null,
    "name": "ProjectEvaluatorTopLabelsPanelQuery",
    "selections": [
      {
        "alias": "projectEvaluator",
        "args": (v3/*:: as any*/),
        "concreteType": null,
        "kind": "LinkedField",
        "name": "node",
        "plural": false,
        "selections": [
          (v4/*:: as any*/)
        ],
        "storageKey": null
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [
      (v1/*:: as any*/),
      (v2/*:: as any*/),
      (v0/*:: as any*/)
    ],
    "kind": "Operation",
    "name": "ProjectEvaluatorTopLabelsPanelQuery",
    "selections": [
      {
        "alias": "projectEvaluator",
        "args": (v3/*:: as any*/),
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
          (v4/*:: as any*/),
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
    "cacheID": "bb9ba8307587c6719b9f12265291953a",
    "id": null,
    "metadata": {},
    "name": "ProjectEvaluatorTopLabelsPanelQuery",
    "operationKind": "query",
    "text": "query ProjectEvaluatorTopLabelsPanelQuery(\n  $projectEvaluatorId: ID!\n  $timeRange: TimeRange!\n  $annotationName: String!\n) {\n  projectEvaluator: node(id: $projectEvaluatorId) {\n    __typename\n    ... on ProjectEvaluator {\n      distribution(timeRange: $timeRange, annotationName: $annotationName) {\n        evaluatedCount\n        labelCounts {\n          label\n          isOther\n          count\n        }\n      }\n    }\n    id\n  }\n}\n"
  }
};
})();

(node as any).hash = "1cacd6956eb838a6b10331cea788eba4";

export default node;
