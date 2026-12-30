/**
 * @generated SignedSource<<c280d1011bb65a8b2107b64df19f731e>>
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
  readonly " $fragmentSpreads": FragmentRefs<"RetentionPoliciesTable_policies" | "UsageByProjectCard_query" | "UsageStats_query">;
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
v1 = {
  "kind": "Variable",
  "name": "timeRange",
  "variableName": "timeRange"
},
v2 = [
  (v1/*:: as any*/)
],
v3 = {
  "kind": "Literal",
  "name": "timeBinConfig",
  "value": {
    "scale": "DAY"
  }
},
v4 = {
  "kind": "Literal",
  "name": "first",
  "value": 1000
},
v5 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "hasNextPage",
  "storageKey": null
},
v6 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "id",
  "storageKey": null
},
v7 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
v8 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientStartColor",
  "storageKey": null
},
v9 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientEndColor",
  "storageKey": null
},
v10 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "__typename",
  "storageKey": null
},
v11 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v12 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
},
v13 = {
  "alias": null,
  "args": null,
  "concreteType": null,
  "kind": "LinkedField",
  "name": "rule",
  "plural": false,
  "selections": [
    (v10/*:: as any*/),
    {
      "kind": "InlineFragment",
      "selections": [
        (v11/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxCount",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v12/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDays",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v12/*:: as any*/),
        (v11/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDaysOrCount",
      "abstractKey": null
    }
  ],
  "storageKey": null
},
v14 = {
  "alias": null,
  "args": null,
  "concreteType": "ProjectTraceRetentionPolicy",
  "kind": "LinkedField",
  "name": "traceRetentionPolicy",
  "plural": false,
  "selections": [
    (v6/*:: as any*/),
    (v7/*:: as any*/),
    (v13/*:: as any*/)
  ],
  "storageKey": null
},
v15 = [
  (v4/*:: as any*/)
],
v16 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "projectCount",
  "storageKey": null
},
v17 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Float"
},
v18 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ProjectTraceRetentionPolicy"
},
v19 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ID"
},
v20 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Int"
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
  "type": "String"
},
v23 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "ProjectConnection"
},
v24 = {
  "enumValues": null,
  "nullable": false,
  "plural": true,
  "type": "ProjectEdge"
},
v25 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "Project"
},
v26 = {
  "enumValues": null,
  "nullable": false,
  "plural": false,
  "type": "PageInfo"
},
v27 = {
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
        "args": (v2/*:: as any*/),
        "kind": "FragmentSpread",
        "name": "UsageByProjectCard_query"
      },
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "RetentionPoliciesTable_policies"
      },
      {
        "args": [
          {
            "kind": "Variable",
            "name": "spanCountTimeRange",
            "variableName": "timeRange"
          },
          (v3/*:: as any*/)
        ],
        "kind": "FragmentSpread",
        "name": "UsageStats_query"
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
          (v4/*:: as any*/),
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
              (v5/*:: as any*/)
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
                  (v6/*:: as any*/),
                  (v7/*:: as any*/),
                  (v8/*:: as any*/),
                  (v9/*:: as any*/),
                  {
                    "alias": null,
                    "args": (v2/*:: as any*/),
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
                  (v14/*:: as any*/)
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
        "args": (v15/*:: as any*/),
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
                  (v6/*:: as any*/),
                  (v7/*:: as any*/),
                  (v13/*:: as any*/),
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "cronExpression",
                    "storageKey": null
                  },
                  (v16/*:: as any*/),
                  {
                    "alias": null,
                    "args": (v15/*:: as any*/),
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
                              (v7/*:: as any*/),
                              (v6/*:: as any*/),
                              (v8/*:: as any*/),
                              (v9/*:: as any*/),
                              (v14/*:: as any*/)
                            ],
                            "storageKey": null
                          }
                        ],
                        "storageKey": null
                      }
                    ],
                    "storageKey": "projects(first:1000)"
                  },
                  (v10/*:: as any*/)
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
              (v5/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projectTraceRetentionPolicies(first:1000)"
      },
      {
        "alias": null,
        "args": (v15/*:: as any*/),
        "filters": null,
        "handle": "connection",
        "key": "RetentionPoliciesTable_projectTraceRetentionPolicies",
        "kind": "LinkedHandle",
        "name": "projectTraceRetentionPolicies"
      },
      {
        "alias": null,
        "args": null,
        "concreteType": "DbTableStats",
        "kind": "LinkedField",
        "name": "dbTableStats",
        "plural": true,
        "selections": [
          {
            "alias": null,
            "args": null,
            "kind": "ScalarField",
            "name": "numBytes",
            "storageKey": null
          }
        ],
        "storageKey": null
      },
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "dbStorageCapacityBytes",
        "storageKey": null
      },
      {
        "alias": null,
        "args": [
          (v3/*:: as any*/),
          (v1/*:: as any*/)
        ],
        "concreteType": "SpanCountTimeSeries",
        "kind": "LinkedField",
        "name": "spanCountTimeSeries",
        "plural": false,
        "selections": [
          {
            "alias": null,
            "args": null,
            "concreteType": "SpanCountTimeSeriesDataPoint",
            "kind": "LinkedField",
            "name": "data",
            "plural": true,
            "selections": [
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "timestamp",
                "storageKey": null
              },
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "totalCount",
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": null
      },
      {
        "alias": null,
        "args": null,
        "concreteType": "ProjectTraceRetentionPolicy",
        "kind": "LinkedField",
        "name": "defaultProjectTraceRetentionPolicy",
        "plural": false,
        "selections": [
          (v6/*:: as any*/),
          (v13/*:: as any*/),
          (v16/*:: as any*/)
        ],
        "storageKey": null
      }
    ]
  },
  "params": {
    "cacheID": "719e43265db70afb92a50decc6a31684",
    "id": null,
    "metadata": {
      "relayTestingSelectionTypeInfo": {
        "dbStorageCapacityBytes": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "Float"
        },
        "dbTableStats": {
          "enumValues": null,
          "nullable": false,
          "plural": true,
          "type": "DbTableStats"
        },
        "dbTableStats.numBytes": (v17/*:: as any*/),
        "defaultProjectTraceRetentionPolicy": (v18/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.id": (v19/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.projectCount": (v20/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.rule": (v21/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.rule.__typename": (v22/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.rule.maxCount": (v20/*:: as any*/),
        "defaultProjectTraceRetentionPolicy.rule.maxDays": (v17/*:: as any*/),
        "numProjects": (v20/*:: as any*/),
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
        "projectTraceRetentionPolicies.edges.cursor": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node": (v18/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.__typename": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.cronExpression": {
          "enumValues": null,
          "nullable": false,
          "plural": false,
          "type": "CronExpression"
        },
        "projectTraceRetentionPolicies.edges.node.id": (v19/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.name": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projectCount": (v20/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects": (v23/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges": (v24/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node": (v25/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.gradientEndColor": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.gradientStartColor": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.id": (v19/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.name": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy": (v18/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.id": (v19/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.name": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule": (v21/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.__typename": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.maxCount": (v20/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.projects.edges.node.traceRetentionPolicy.rule.maxDays": (v17/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule": (v21/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.__typename": (v22/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.maxCount": (v20/*:: as any*/),
        "projectTraceRetentionPolicies.edges.node.rule.maxDays": (v17/*:: as any*/),
        "projectTraceRetentionPolicies.pageInfo": (v26/*:: as any*/),
        "projectTraceRetentionPolicies.pageInfo.endCursor": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "String"
        },
        "projectTraceRetentionPolicies.pageInfo.hasNextPage": (v27/*:: as any*/),
        "projects": (v23/*:: as any*/),
        "projects.edges": (v24/*:: as any*/),
        "projects.edges.node": (v25/*:: as any*/),
        "projects.edges.node.gradientEndColor": (v22/*:: as any*/),
        "projects.edges.node.gradientStartColor": (v22/*:: as any*/),
        "projects.edges.node.id": (v19/*:: as any*/),
        "projects.edges.node.name": (v22/*:: as any*/),
        "projects.edges.node.recordCount": (v20/*:: as any*/),
        "projects.edges.node.startTime": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "DateTime"
        },
        "projects.edges.node.traceRetentionPolicy": (v18/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.id": (v19/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.name": (v22/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule": (v21/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.__typename": (v22/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.maxCount": (v20/*:: as any*/),
        "projects.edges.node.traceRetentionPolicy.rule.maxDays": (v17/*:: as any*/),
        "projects.pageInfo": (v26/*:: as any*/),
        "projects.pageInfo.hasNextPage": (v27/*:: as any*/),
        "spanCountTimeSeries": {
          "enumValues": null,
          "nullable": false,
          "plural": false,
          "type": "SpanCountTimeSeries"
        },
        "spanCountTimeSeries.data": {
          "enumValues": null,
          "nullable": false,
          "plural": true,
          "type": "SpanCountTimeSeriesDataPoint"
        },
        "spanCountTimeSeries.data.timestamp": {
          "enumValues": null,
          "nullable": false,
          "plural": false,
          "type": "DateTime"
        },
        "spanCountTimeSeries.data.totalCount": {
          "enumValues": null,
          "nullable": true,
          "plural": false,
          "type": "Int"
        }
      }
    },
    "name": "UsageByProjectCardTestQuery",
    "operationKind": "query",
    "text": "query UsageByProjectCardTestQuery(\n  $timeRange: TimeRange!\n) {\n  ...UsageByProjectCard_query_3E0ZE6\n  ...RetentionPoliciesTable_policies\n  ...UsageStats_query_Zxf3O\n}\n\nfragment RetentionPoliciesTable_policies on Query {\n  projectTraceRetentionPolicies(first: 1000) {\n    edges {\n      node {\n        ...RetentionPoliciesTable_retentionPolicy\n        id\n        __typename\n      }\n      cursor\n    }\n    pageInfo {\n      endCursor\n      hasNextPage\n    }\n  }\n}\n\nfragment RetentionPoliciesTable_retentionPolicy on ProjectTraceRetentionPolicy {\n  id\n  name\n  cronExpression\n  rule {\n    __typename\n    ... on TraceRetentionRuleMaxCount {\n      maxCount\n    }\n    ... on TraceRetentionRuleMaxDays {\n      maxDays\n    }\n    ... on TraceRetentionRuleMaxDaysOrCount {\n      maxDays\n      maxCount\n    }\n  }\n  projectCount\n  projects(first: 1000) {\n    edges {\n      node {\n        name\n        id\n        gradientStartColor\n        gradientEndColor\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n}\n\nfragment UsageByProjectCard_projectRetentionPolicy on Project {\n  traceRetentionPolicy {\n    id\n    name\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n  }\n}\n\nfragment UsageByProjectCard_query_3E0ZE6 on Query {\n  numProjects\n  projects(first: 1000, sort: {col: endTime, dir: desc}, filter: {kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR]}) {\n    pageInfo {\n      hasNextPage\n    }\n    edges {\n      node {\n        id\n        name\n        gradientStartColor\n        gradientEndColor\n        recordCount(timeRange: $timeRange)\n        startTime\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n  projectTraceRetentionPolicies(first: 1000) {\n    edges {\n      node {\n        id\n        name\n        rule {\n          __typename\n          ... on TraceRetentionRuleMaxCount {\n            maxCount\n          }\n          ... on TraceRetentionRuleMaxDays {\n            maxDays\n          }\n          ... on TraceRetentionRuleMaxDaysOrCount {\n            maxDays\n            maxCount\n          }\n        }\n      }\n    }\n  }\n}\n\nfragment UsageStats_query_Zxf3O on Query {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n  spanCountTimeSeries(timeRange: $timeRange, timeBinConfig: {scale: DAY}) {\n    data {\n      timestamp\n      totalCount\n    }\n  }\n  defaultProjectTraceRetentionPolicy {\n    id\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n    projectCount\n  }\n}\n"
  }
};
})();

(node as any).hash = "7c5d4f844c6ee95a2c7b59fc5a55f081";

export default node;
