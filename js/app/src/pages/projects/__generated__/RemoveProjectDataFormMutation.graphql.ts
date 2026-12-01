/**
 * @generated SignedSource<<c5f11574ca098c3ee3c0c4de65c4c013>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type ClearProjectInput = {
  endTime?: string | null;
  id: string;
};
export type TimeRange = {
  end?: string | null;
  start?: string | null;
};
export type RemoveProjectDataFormMutation$variables = {
  input: ClearProjectInput;
  projectId: string;
  timeRange: TimeRange;
};
export type RemoveProjectDataFormMutation$data = {
  readonly clearProject: {
    readonly node: {
      readonly " $fragmentSpreads": FragmentRefs<"ProjectsPageProjectMetricsFragment">;
    };
  };
};
export type RemoveProjectDataFormMutation = {
  response: RemoveProjectDataFormMutation$data;
  variables: RemoveProjectDataFormMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "input"
  },
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "projectId"
  },
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "timeRange"
  }
],
v1 = [
  {
    "kind": "Variable",
    "name": "input",
    "variableName": "input"
  }
],
v2 = [
  {
    "kind": "Variable",
    "name": "id",
    "variableName": "projectId"
  }
],
v3 = {
  "kind": "Variable",
  "name": "timeRange",
  "variableName": "timeRange"
},
v4 = [
  (v3/*:: as any*/)
];
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "RemoveProjectDataFormMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "Query",
        "kind": "LinkedField",
        "name": "clearProject",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": (v2/*:: as any*/),
            "concreteType": null,
            "kind": "LinkedField",
            "name": "node",
            "plural": false,
            "selections": [
              {
                "args": (v4/*:: as any*/),
                "kind": "FragmentSpread",
                "name": "ProjectsPageProjectMetricsFragment"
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
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "RemoveProjectDataFormMutation",
    "selections": [
      {
        "alias": null,
        "args": (v1/*:: as any*/),
        "concreteType": "Query",
        "kind": "LinkedField",
        "name": "clearProject",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": (v2/*:: as any*/),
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
              {
                "kind": "InlineFragment",
                "selections": [
                  {
                    "alias": null,
                    "args": (v4/*:: as any*/),
                    "kind": "ScalarField",
                    "name": "traceCount",
                    "storageKey": null
                  },
                  {
                    "alias": null,
                    "args": (v4/*:: as any*/),
                    "kind": "ScalarField",
                    "name": "sessionCount",
                    "storageKey": null
                  },
                  {
                    "alias": "latencyMsP50",
                    "args": [
                      {
                        "kind": "Literal",
                        "name": "probability",
                        "value": 0.5
                      },
                      (v3/*:: as any*/)
                    ],
                    "kind": "ScalarField",
                    "name": "latencyMsQuantile",
                    "storageKey": null
                  }
                ],
                "type": "Project",
                "abstractKey": null
              },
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
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "b0aa43606da83bb2ef9e48ca1f4e4b0b",
    "id": null,
    "metadata": {},
    "name": "RemoveProjectDataFormMutation",
    "operationKind": "mutation",
    "text": "mutation RemoveProjectDataFormMutation(\n  $input: ClearProjectInput!\n  $projectId: ID!\n  $timeRange: TimeRange!\n) {\n  clearProject(input: $input) {\n    node(id: $projectId) {\n      __typename\n      ...ProjectsPageProjectMetricsFragment_3E0ZE6\n      id\n    }\n  }\n}\n\nfragment ProjectsPageProjectMetricsFragment_3E0ZE6 on Project {\n  traceCount(timeRange: $timeRange)\n  sessionCount(timeRange: $timeRange)\n  latencyMsP50: latencyMsQuantile(probability: 0.5, timeRange: $timeRange)\n}\n"
  }
};
})();

(node as any).hash = "0b23b640082d957caaf885e37cf7faf1";

export default node;
