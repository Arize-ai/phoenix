/**
 * @generated SignedSource<<13a8d222fb507b22271c5cb49f51f6d6>>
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
export type settingsGeneralPageLoaderQuery$variables = {
  spanCountTimeRange: TimeRange;
  timeBinConfig: TimeBinConfig;
};
export type settingsGeneralPageLoaderQuery$data = {
  readonly " $fragmentSpreads": FragmentRefs<"UsageSummaryCard_query">;
};
export type settingsGeneralPageLoaderQuery = {
  response: settingsGeneralPageLoaderQuery$data;
  variables: settingsGeneralPageLoaderQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "spanCountTimeRange"
  },
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "timeBinConfig"
  }
],
v1 = [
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
v2 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "id",
  "storageKey": null
},
v3 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxCount",
  "storageKey": null
},
v4 = {
  "alias": null,
  "args": null,
  "kind": "ScalarField",
  "name": "maxDays",
  "storageKey": null
};
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "settingsGeneralPageLoaderQuery",
    "selections": [
      {
        "args": (v1/*:: as any*/),
        "kind": "FragmentSpread",
        "name": "UsageSummaryCard_query"
      }
    ],
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "settingsGeneralPageLoaderQuery",
    "selections": [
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
        "args": (v1/*:: as any*/),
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
          {
            "kind": "Literal",
            "name": "first",
            "value": 1000
          },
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
              {
                "alias": null,
                "args": null,
                "kind": "ScalarField",
                "name": "hasNextPage",
                "storageKey": null
              }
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
                  (v2/*:: as any*/),
                  {
                    "alias": null,
                    "args": null,
                    "concreteType": "ProjectTraceRetentionPolicy",
                    "kind": "LinkedField",
                    "name": "traceRetentionPolicy",
                    "plural": false,
                    "selections": [
                      (v2/*:: as any*/),
                      {
                        "alias": null,
                        "args": null,
                        "kind": "ScalarField",
                        "name": "name",
                        "storageKey": null
                      },
                      {
                        "alias": null,
                        "args": null,
                        "concreteType": null,
                        "kind": "LinkedField",
                        "name": "rule",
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
                              (v3/*:: as any*/)
                            ],
                            "type": "TraceRetentionRuleMaxCount",
                            "abstractKey": null
                          },
                          {
                            "kind": "InlineFragment",
                            "selections": [
                              (v4/*:: as any*/)
                            ],
                            "type": "TraceRetentionRuleMaxDays",
                            "abstractKey": null
                          },
                          {
                            "kind": "InlineFragment",
                            "selections": [
                              (v4/*:: as any*/),
                              (v3/*:: as any*/)
                            ],
                            "type": "TraceRetentionRuleMaxDaysOrCount",
                            "abstractKey": null
                          }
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
            "storageKey": null
          }
        ],
        "storageKey": "projects(filter:{\"kinds\":[\"STANDARD\",\"PLAYGROUND\",\"EXPERIMENT\",\"EVALUATOR\"]},first:1000,sort:{\"col\":\"endTime\",\"dir\":\"desc\"})"
      }
    ]
  },
  "params": {
    "cacheID": "0b6f70fc089af66c81b487ad73be6dbc",
    "id": null,
    "metadata": {},
    "name": "settingsGeneralPageLoaderQuery",
    "operationKind": "query",
    "text": "query settingsGeneralPageLoaderQuery(\n  $spanCountTimeRange: TimeRange!\n  $timeBinConfig: TimeBinConfig!\n) {\n  ...UsageSummaryCard_query_4vfmkN\n}\n\nfragment UsageSummaryCard_query_4vfmkN on Query {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n  spanCountTimeSeries(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig) {\n    data {\n      timestamp\n      totalCount\n    }\n  }\n  projects(first: 1000, sort: {col: endTime, dir: desc}, filter: {kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR]}) {\n    pageInfo {\n      hasNextPage\n    }\n    edges {\n      node {\n        id\n        traceRetentionPolicy {\n          id\n          name\n          rule {\n            __typename\n            ... on TraceRetentionRuleMaxCount {\n              maxCount\n            }\n            ... on TraceRetentionRuleMaxDays {\n              maxDays\n            }\n            ... on TraceRetentionRuleMaxDaysOrCount {\n              maxDays\n              maxCount\n            }\n          }\n        }\n      }\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "d104d795de970d3a1a85278a149474f8";

export default node;
