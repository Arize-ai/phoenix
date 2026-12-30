/**
 * @generated SignedSource<<2932b2e8832e3ce8dfc6fdc47bbaf662>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type TimeRange = {
  end?: string | null;
  start?: string | null;
};
export type UsageByProjectCardTestQuery$variables = {
  timeRange: TimeRange;
};
export type UsageByProjectCardTestQuery$data = {
  readonly " $fragmentSpreads": FragmentRefs<"RetentionPoliciesTable_policies" | "UsageByProjectCard_query">;
};
export type UsageByProjectCardTestQuery = {
  response: UsageByProjectCardTestQuery$data;
  variables: UsageByProjectCardTestQuery$variables;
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
    "kind": "Variable",
    "name": "timeRange",
    "variableName": "timeRange"
  }
],
v2 = {
  "kind": "Literal",
  "name": "first",
  "value": 1000
},
v3 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "hasNextPage",
  "storageKey": null
},
v4 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "id",
  "storageKey": null
},
v5 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
v6 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientStartColor",
  "storageKey": null
},
v7 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientEndColor",
  "storageKey": null
},
v8 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "__typename",
  "storageKey": null
},
v9 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v10 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
},
v11 = {
  "alias": null,
  "args": null,
  "concreteType": null,
  "kind": "LinkedField",
  "name": "rule",
  "plural": false,
  "selections": [
    (v8/*:: as any*/),
    {
      "kind": "InlineFragment",
      "selections": [
        (v9/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxCount",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v10/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDays",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v10/*:: as any*/),
        (v9/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDaysOrCount",
      "abstractKey": null
    }
  ],
  "storageKey": null
},
v12 = {
  "alias": null,
  "args": null,
  "concreteType": "ProjectTraceRetentionPolicy",
  "kind": "LinkedField",
  "name": "traceRetentionPolicy",
  "plural": false,
  "selections": [
    (v4/*:: as any*/),
    (v5/*:: as any*/),
    (v11/*:: as any*/)
  ],
  "storageKey": null
},
v13 = [
  (v2/*:: as any*/)
],
v14 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Int"
},
v15 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "String"
},
v16 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ProjectTraceRetentionPolicy"
},
v17 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ID"
},
v18 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ProjectConnection"
},
v19 = {
  "enumValues": null,
  "nullable": false,
  "plural": true,
  "type": "ProjectEdge"
},
v20 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Project"
},
v21 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "TraceRetentionRule"
},
v22 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Float"
},
v23 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "PageInfo"
},
v24 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Boolean"
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "UsageByProjectCardTestQuery",
    "selections": [
      {
        "args": (v1/*:: as any*/),
        "kind": "FragmentSpread",
        "name": "UsageByProjectCard_query"
      },
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "RetentionPoliciesTable_policies"
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "UsageByProjectCardTestQuery",
    "selections": [
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "numProjects",
        "storageKey": null
      },
      {
        "alias": null,
        "args": [
          {
            "kind": "Literal",
            "name": "filter",
            "value": {
              "kinds": [
                "STANDARD",
                "PLAYGROUND",
                "EXPERIMENT",
                "EVALUATOR"
              ]
            }
          },
          (v2/*:: as any*/),
          {
            "kind": "Literal",
            "name": "sort",
            "value": {
              "col": "endTime",
              "dir": "desc"
            }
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
            "concreteType": "PageInfo",
            "kind": "LinkedField",
            "name": "pageInfo",
            "plural": false,
            "selections": [
              (v3/*:: as any*/)
            ],
            "storageKey": null
          },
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
                  (v4/*:: as any*/),
                  (v5/*:: as any*/),
                  (v6/*:: as any*/),
                  (v7/*:: as any*/),
                  {
                    "alias": null,
                    "args": (v1/*:: as any*/),
                    "kind": "ScalarField",
                    "name": "recordCount",
                    "storageKey": null
                  },
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "startTime",
                    "storageKey": null
                  },
                  (v12/*:: as any*/)
                ],
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projects(filter:{\"kinds\":[\"STANDARD\",\"PLAYGROUND\",\"EXPERIMENT\",\"EVALUATOR\"]},first:1000,sort:{\"col\":\"endTime\",\"dir\":\"desc\"})"
      },
      {
        "alias": null,
        "args": (v13/*:: as any*/),
        "concreteType": "ProjectTraceRetentionPolicyConnection",
        "kind": "LinkedField",
        "name": "projectTraceRetentionPolicies",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "ProjectTraceRetentionPolicyEdge",
            "kind": "LinkedField",
            "name": "edges",
            "plural": true,
            "selections": [
              {
                "alias": null,
                "args": null,
                "concreteType": "ProjectTraceRetentionPolicy",
                "kind": "LinkedField",
                "name": "node",
                "plural": false,
                "selections": [
                  (v4/*:: as any*/),
                  (v5/*:: as any*/),
                  (v11/*:: as any*/),
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "cronExpression",
                    "storageKey": null
                  },
                  {
                    "alias": null,
                    "args": (v13/*:: as any*/),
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
                              (v5/*:: as any*/),
                              (v4/*:: as any*/),
                              (v6/*:: as any*/),
                              (v7/*:: as any*/),
                              (v12/*:: as any*/)
                            ],
                            "storageKey": null
                          }
                        ],
                        "storageKey": null
                      }
                    ],
                    "storageKey": "projects(first:1000)"
                  },
                  (v8/*:: as any*/)
                ],
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "cursor",
                "storageKey": null
              }
            ],
            "storageKey": null
          },
          {
            "alias": null,
            "args": null,
            "concreteType": "PageInfo",
            "kind": "LinkedField",
            "name": "pageInfo",
            "plural": false,
            "selections": [
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "endCursor",
                "storageKey": null
              },
              (v3/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projectTraceRetentionPolicies(first:1000)"
      },
      {
        "alias": null,
        "args": (v13/*:: as any*/),
        "filters": null,
        "handle": "connection",
        "key": "RetentionPoliciesTable_projectTraceRetentionPolicies",
        "kind": "LinkedHandle",
        "name": "projectTraceRetentionPolicies"
      }
    ]
  },
  "params": {
    "cacheID": "acaddc5d1ac8ae17b80aa7f06568b847",
    "id": null,
    "metadata": {
      "relayTestingSelectionTypeInfo": {
        "numProjects": (v14/*:: as any*/),
        "projectTraceRetentionPolicies": {
          "enumValues": null,
          "nullable": false,
          "plural": false,
          "type": "ProjectTraceRetentionPolicyConnection"
        },
        "projectTraceRetentionPolicies.edges": {
          "enumValues": null,
          "nullable": false,
          "plural": true,
          "type": "ProjectTraceRetentionPolicyEdge"
        },
        "projectTraceRetentionPolicies.edges.cursor": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node": (v16/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.__typename": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.cronExpression": {
          "enumValues": null,
          "nullable": false,
          "plural": false,
          "type": "CronExpression"
        },
        "projectTraceRetentionPolicies.edges.node.id": (v17/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.name": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects": (v18/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges": (v19/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node": (v20/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.gradientEndColor": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.gradientStartColor": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.id": (v17/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.name": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy": (v16/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.id": (v17/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.name": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule": (v21/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.__typename": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.maxCount": (v14/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.maxDays": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule": (v21/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.__typename": (v15/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.maxCount": (v14/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.maxDays": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.pageInfo": (v23/*:: as any*/),
        "projectTraceRetentionPolicies.pageInfo.endCursor": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "String"
        },
        "projectTraceRetentionPolicies.pageInfo.hasNextPage": (v24/*:: as any*/),
        "projects": (v18/*:: as any*/),
        "projects.edges": (v19/*:: as any*/),
        "projects.edges.node": (v20/*:: as any*/),
        "projects.edges.node.gradientEndColor": (v15/*:: as any*/),
        "projects.edges.node.gradientStartColor": (v15/*:: as any*/),
        "projects.edges.node.id": (v17/*:: as any*/),
        "projects.edges.node.name": (v15/*:: as any*/),
        "projects.edges.node.recordCount": (v14/*:: as any*/),
        "projects.edges.node.startTime": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "DateTime"
        },
        "projects.edges.node.traceRetentionPolicy": (v16/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.id": (v17/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.name": (v15/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule": (v21/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.__typename": (v15/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.maxCount": (v14/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.maxDays": (v22/*:: as any*/),
        "projects.pageInfo": (v23/*:: as any*/),
        "projects.pageInfo.hasNextPage": (v24/*:: as any*/)
      }
    },
    "name": "UsageByProjectCardTestQuery",
    "operationKind": "query",
    "text": "query UsageByProjectCardTestQuery(\n  $timeRange: TimeRange!\n) {\n  ...UsageByProjectCard_query_3E0ZE6\n  ...RetentionPoliciesTable_policies\n}\n\nfragment RetentionPoliciesTable_policies on Query {\n  projectTraceRetentionPolicies(first: 1000) {\n    edges {\n      node {\n        ...RetentionPoliciesTable_retentionPolicy\n        id\n        __typename\n      }\n      cursor\n    }\n    pageInfo {\n      endCursor\n      hasNextPage\n    }\n  }\n}\n\nfragment RetentionPoliciesTable_retentionPolicy on ProjectTraceRetentionPolicy {\n  id\n  name\n  cronExpression\n  rule {\n    __typename\n    ... on TraceRetentionRuleMaxCount {\n      maxCount\n    }\n    ... on TraceRetentionRuleMaxDays {\n      maxDays\n    }\n    ... on TraceRetentionRuleMaxDaysOrCount {\n      maxDays\n      maxCount\n    }\n  }\n  projects(first: 1000) {\n    edges {\n      node {\n        name\n        id\n        gradientStartColor\n        gradientEndColor\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n}\n\nfragment UsageByProjectCard_projectRetentionPolicy on Project {\n  traceRetentionPolicy {\n    id\n    name\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n  }\n}\n\nfragment UsageByProjectCard_query_3E0ZE6 on Query {\n  numProjects\n  projects(first: 1000, sort: {col: endTime, dir: desc}, filter: {kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR]}) {\n    pageInfo {\n      hasNextPage\n    }\n    edges {\n      node {\n        id\n        name\n        gradientStartColor\n        gradientEndColor\n        recordCount(timeRange: $timeRange)\n        startTime\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n  projectTraceRetentionPolicies(first: 1000) {\n    edges {\n      node {\n        id\n        name\n        rule {\n          __typename\n          ... on TraceRetentionRuleMaxCount {\n            maxCount\n          }\n          ... on TraceRetentionRuleMaxDays {\n            maxDays\n          }\n          ... on TraceRetentionRuleMaxDaysOrCount {\n            maxDays\n            maxCount\n          }\n        }\n      }\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "d4b75293195dcc8004b7c34030894847";

export default node;
