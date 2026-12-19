/**
 * @generated SignedSource<<875ff3409eff13cd37f00960e09cfa41>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type TimeBinScale = "DAY" | "HOUR" | "MINUTE" | "MONTH" | "WEEK" | "YEAR";
export type TimeRange = {
  end?: string | null;
  start?: string | null;
};
export type TimeBinConfig = {
  scale?: TimeBinScale;
  unitsPerBin?: number;
  utcOffsetMinutes?: number;
};
export type settingsDataPageLoaderQuery$variables = {
  spanCountTimeRange: TimeRange;
  timeBinConfig: TimeBinConfig;
  timeRange: TimeRange;
};
export type settingsDataPageLoaderQuery$data = {
  readonly " $fragmentSpreads": FragmentRefs<"DatabaseStatCard_query" | "DatabaseTablesCard_query" | "ProjectsStatCard_query" | "RemovedByRetentionStatCard_query" | "RetentionPoliciesTable_policies" | "SpanVolumeCard_query" | "UsageByProjectCard_query">;
};
export type settingsDataPageLoaderQuery = {
  response: settingsDataPageLoaderQuery$data;
  variables: settingsDataPageLoaderQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "spanCountTimeRange"
},
v1 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "timeBinConfig"
},
v2 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "timeRange"
},
v3 = [
  {
    "kind": "Variable",
    "name": "timeBinConfig",
    "variableName": "timeBinConfig"
  },
  {
    "kind": "Variable",
    "name": "timeRange",
    "variableName": "spanCountTimeRange"
  }
],
v4 = [
  {
    "kind": "Variable",
    "name": "timeRange",
    "variableName": "timeRange"
  }
],
v5 = {
  "kind": "Literal",
  "name": "first",
  "value": 1000
},
v6 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "hasNextPage",
  "storageKey": null
},
v7 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "id",
  "storageKey": null
},
v8 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "name",
  "storageKey": null
},
v9 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientStartColor",
  "storageKey": null
},
v10 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "gradientEndColor",
  "storageKey": null
},
v11 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "__typename",
  "storageKey": null
},
v12 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v13 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
},
v14 = {
  "alias": null,
  "args": null,
  "concreteType": null,
  "kind": "LinkedField",
  "name": "rule",
  "plural": false,
  "selections": [
    (v11/*:: as any*/),
    {
      "kind": "InlineFragment",
      "selections": [
        (v12/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxCount",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v13/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDays",
      "abstractKey": null
    },
    {
      "kind": "InlineFragment",
      "selections": [
        (v13/*:: as any*/),
        (v12/*:: as any*/)
      ],
      "type": "TraceRetentionRuleMaxDaysOrCount",
      "abstractKey": null
    }
  ],
  "storageKey": null
},
v15 = {
  "alias": null,
  "args": null,
  "concreteType": "ProjectTraceRetentionPolicy",
  "kind": "LinkedField",
  "name": "traceRetentionPolicy",
  "plural": false,
  "selections": [
    (v7/*:: as any*/),
    (v8/*:: as any*/),
    (v14/*:: as any*/)
  ],
  "storageKey": null
},
v16 = [
  (v5/*:: as any*/)
];
return {
  "fragment": {
    "argumentDefinitions": [
      (v0/*:: as any*/),
      (v1/*:: as any*/),
      (v2/*:: as any*/)
    ],
    "kind": "Fragment",
    "metadata": null,
    "name": "settingsDataPageLoaderQuery",
    "selections": [
      {
        "args": (v3/*:: as any*/),
        "kind": "FragmentSpread",
        "name": "SpanVolumeCard_query"
      },
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "ProjectsStatCard_query"
      },
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "DatabaseStatCard_query"
      },
      {
        "args": null,
        "kind": "FragmentSpread",
        "name": "DatabaseTablesCard_query"
      },
      {
        "args": (v4/*:: as any*/),
        "kind": "FragmentSpread",
        "name": "RemovedByRetentionStatCard_query"
      },
      {
        "args": (v4/*:: as any*/),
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
    "argumentDefinitions": [
      (v2/*:: as any*/),
      (v0/*:: as any*/),
      (v1/*:: as any*/)
    ],
    "kind": "Operation",
    "name": "settingsDataPageLoaderQuery",
    "selections": [
      {
        "alias": null,
        "args": (v3/*:: as any*/),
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
          (v5/*:: as any*/)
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
              (v6/*:: as any*/)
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
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "endTime",
                    "storageKey": null
                  },
                  (v7/*:: as any*/),
                  (v8/*:: as any*/),
                  (v9/*:: as any*/),
                  (v10/*:: as any*/),
                  {
                    "alias": null,
                    "args": (v4/*:: as any*/),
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
                  (v15/*:: as any*/)
                ],
                "storageKey": null
              }
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projects(filter:{\"kinds\":[\"STANDARD\",\"PLAYGROUND\",\"EXPERIMENT\",\"EVALUATOR\"]},first:1000)"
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
          },
          {
            "alias": null,
            "args": null,
            "kind": "ScalarField",
            "name": "tableName",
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
        "args": (v4/*:: as any*/),
        "kind": "ScalarField",
        "name": "numSpansRemovedByRetention",
        "storageKey": null
      },
      {
        "alias": null,
        "args": (v16/*:: as any*/),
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
                  (v7/*:: as any*/),
                  (v8/*:: as any*/),
                  {
                    "alias": null,
                    "args": null,
                    "kind": "ScalarField",
                    "name": "cronExpression",
                    "storageKey": null
                  },
                  (v14/*:: as any*/),
                  {
                    "alias": null,
                    "args": (v16/*:: as any*/),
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
                              (v8/*:: as any*/),
                              (v7/*:: as any*/),
                              (v9/*:: as any*/),
                              (v10/*:: as any*/),
                              (v15/*:: as any*/)
                            ],
                            "storageKey": null
                          }
                        ],
                        "storageKey": null
                      }
                    ],
                    "storageKey": "projects(first:1000)"
                  },
                  (v11/*:: as any*/)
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
              (v6/*:: as any*/)
            ],
            "storageKey": null
          }
        ],
        "storageKey": "projectTraceRetentionPolicies(first:1000)"
      },
      {
        "alias": null,
        "args": (v16/*:: as any*/),
        "filters": null,
        "handle": "connection",
        "key": "RetentionPoliciesTable_projectTraceRetentionPolicies",
        "kind": "LinkedHandle",
        "name": "projectTraceRetentionPolicies"
      }
    ]
  },
  "params": {
    "cacheID": "f47354053a443959d3ee021e986e2e01",
    "id": null,
    "metadata": {},
    "name": "settingsDataPageLoaderQuery",
    "operationKind": "query",
    "text": "query settingsDataPageLoaderQuery(\n  $timeRange: TimeRange!\n  $spanCountTimeRange: TimeRange!\n  $timeBinConfig: TimeBinConfig!\n) {\n  ...SpanVolumeCard_query_4vfmkN\n  ...ProjectsStatCard_query\n  ...DatabaseStatCard_query\n  ...DatabaseTablesCard_query\n  ...RemovedByRetentionStatCard_query_3E0ZE6\n  ...UsageByProjectCard_query_3E0ZE6\n  ...RetentionPoliciesTable_policies\n}\n\nfragment DatabaseStatCard_query on Query {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n}\n\nfragment DatabaseTablesCard_query on Query {\n  dbTableStats {\n    tableName\n    numBytes\n  }\n  dbStorageCapacityBytes\n}\n\nfragment ProjectsStatCard_query on Query {\n  numProjects\n  projects(first: 1000, filter: {kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR]}) {\n    pageInfo {\n      hasNextPage\n    }\n    edges {\n      node {\n        endTime\n        id\n      }\n    }\n  }\n}\n\nfragment RemovedByRetentionStatCard_query_3E0ZE6 on Query {\n  numSpansRemovedByRetention(timeRange: $timeRange)\n}\n\nfragment RetentionPoliciesTable_policies on Query {\n  projectTraceRetentionPolicies(first: 1000) {\n    edges {\n      node {\n        ...RetentionPoliciesTable_retentionPolicy\n        id\n        __typename\n      }\n      cursor\n    }\n    pageInfo {\n      endCursor\n      hasNextPage\n    }\n  }\n}\n\nfragment RetentionPoliciesTable_retentionPolicy on ProjectTraceRetentionPolicy {\n  id\n  name\n  cronExpression\n  rule {\n    __typename\n    ... on TraceRetentionRuleMaxCount {\n      maxCount\n    }\n    ... on TraceRetentionRuleMaxDays {\n      maxDays\n    }\n    ... on TraceRetentionRuleMaxDaysOrCount {\n      maxDays\n      maxCount\n    }\n  }\n  projects(first: 1000) {\n    edges {\n      node {\n        name\n        id\n        gradientStartColor\n        gradientEndColor\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n}\n\nfragment SpanVolumeCard_query_4vfmkN on Query {\n  spanCountTimeSeries(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig) {\n    data {\n      timestamp\n      totalCount\n    }\n  }\n}\n\nfragment UsageByProjectCard_projectRetentionPolicy on Project {\n  traceRetentionPolicy {\n    id\n    name\n    rule {\n      __typename\n      ... on TraceRetentionRuleMaxCount {\n        maxCount\n      }\n      ... on TraceRetentionRuleMaxDays {\n        maxDays\n      }\n      ... on TraceRetentionRuleMaxDaysOrCount {\n        maxDays\n        maxCount\n      }\n    }\n  }\n}\n\nfragment UsageByProjectCard_query_3E0ZE6 on Query {\n  numProjects\n  projects(first: 1000, filter: {kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR]}) {\n    pageInfo {\n      hasNextPage\n    }\n    edges {\n      node {\n        id\n        name\n        gradientStartColor\n        gradientEndColor\n        recordCount(timeRange: $timeRange)\n        startTime\n        ...UsageByProjectCard_projectRetentionPolicy\n      }\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "2273ef57d19c6f09155c57e05816acd1";

export default node;
