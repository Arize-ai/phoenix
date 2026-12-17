/**
 * @generated SignedSource<<777e0816258634f5e243e449ce5e4891>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type AutomationRunStatus = "FAILED" | "RUNNING" | "SUCCEEDED" | "TIMED_OUT";
export type CreateAutomationRunInput = {
  automationId: string;
};
export type RunAutomationButtonMutation$variables = {
  connections: ReadonlyArray<string>;
  input: CreateAutomationRunInput;
};
export type RunAutomationButtonMutation$data = {
  readonly createAutomationRun: {
    readonly automation: {
      readonly id: string;
      readonly lastRun: {
        readonly error: string | null;
        readonly finishedAt: string | null;
        readonly id: string;
        readonly startedAt: string;
        readonly status: AutomationRunStatus;
        readonly summary: string | null;
      } | null;
    };
    readonly run: {
      readonly id: string;
      readonly " $fragmentSpreads": FragmentRefs<"AutomationRunHistory_run">;
    };
  };
};
export type RunAutomationButtonMutation = {
  response: RunAutomationButtonMutation$data;
  variables: RunAutomationButtonMutation$variables;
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
  "name": "status",
  "storageKey": null
},
v5 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "startedAt",
  "storageKey": null
},
v6 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "finishedAt",
  "storageKey": null
},
v7 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "summary",
  "storageKey": null
},
v8 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "error",
  "storageKey": null
},
v9 = {
  "alias": null,
  "args": null,
  "concreteType": "Automation",
  "kind": "LinkedField",
  "name": "automation",
  "plural": false,
  "selections": [
    (v3/*:: as any*/),
    {
      "alias": null,
      "args": null,
      "concreteType": "AutomationRun",
      "kind": "LinkedField",
      "name": "lastRun",
      "plural": false,
      "selections": [
        (v3/*:: as any*/),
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
};
return {
  "fragment": {
    "argumentDefinitions": [
      (v0/*:: as any*/),
      (v1/*:: as any*/)
    ],
    "kind": "Fragment",
    "metadata": null,
    "name": "RunAutomationButtonMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "CreateAutomationRunMutationPayload",
        "kind": "LinkedField",
        "name": "createAutomationRun",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "AutomationRun",
            "kind": "LinkedField",
            "name": "run",
            "plural": false,
            "selections": [
              (v3/*:: as any*/),
              {
                "args": null,
                "kind": "FragmentSpread",
                "name": "AutomationRunHistory_run"
              }
            ],
            "storageKey": null
          },
          (v9/*:: as any*/)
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
    "name": "RunAutomationButtonMutation",
    "selections": [
      {
        "alias": null,
        "args": (v2/*:: as any*/),
        "concreteType": "CreateAutomationRunMutationPayload",
        "kind": "LinkedField",
        "name": "createAutomationRun",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "AutomationRun",
            "kind": "LinkedField",
            "name": "run",
            "plural": false,
            "selections": [
              (v3/*:: as any*/),
              (v4/*:: as any*/),
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "triggeredBy",
                "storageKey": null
              },
              (v5/*:: as any*/),
              (v6/*:: as any*/),
              (v7/*:: as any*/),
              (v8/*:: as any*/),
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "traceId",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "agentSessionId",
                "storageKey": null
              }
            ],
            "storageKey": null
          },
          {
            "alias": null,
            "args": null,
            "filters": null,
            "handle": "prependNode",
            "key": "",
            "kind": "LinkedHandle",
            "name": "run",
            "handleArgs": [
              {
                "kind": "Variable",
                "name": "connections",
                "variableName": "connections"
              },
              {
                "kind": "Literal",
                "name": "edgeTypeName",
                "value": "AutomationRunEdge"
              }
            ]
          },
          (v9/*:: as any*/)
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "a510a848a7aaf8c182d107f2fea9d35e",
    "id": null,
    "metadata": {},
    "name": "RunAutomationButtonMutation",
    "operationKind": "mutation",
    "text": "mutation RunAutomationButtonMutation(\n  $input: CreateAutomationRunInput!\n) {\n  createAutomationRun(input: $input) {\n    run {\n      id\n      ...AutomationRunHistory_run\n    }\n    automation {\n      id\n      lastRun {\n        id\n        status\n        startedAt\n        finishedAt\n        summary\n        error\n      }\n    }\n  }\n}\n\nfragment AutomationRunHistory_run on AutomationRun {\n  id\n  status\n  triggeredBy\n  startedAt\n  finishedAt\n  summary\n  error\n  traceId\n  agentSessionId\n}\n"
  }
};
})();

(node as any).hash = "b5339b21ccc5ed066cc300574633c959";

export default node;
