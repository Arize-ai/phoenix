/**
 * @generated SignedSource<<c3fac83a8b13e459bc5625c3c5271e5b>>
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
];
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
      }
    ]
  },
  "params": {
    "cacheID": "4ab14ebbec61e5ddb6e59dbd4a8e12e4",
    "id": null,
    "metadata": {},
    "name": "settingsGeneralPageLoaderQuery",
    "operationKind": "query",
    "text": "query settingsGeneralPageLoaderQuery(\n  $spanCountTimeRange: TimeRange!\n  $timeBinConfig: TimeBinConfig!\n) {\n  ...UsageSummaryCard_query_4vfmkN\n}\n\nfragment UsageSummaryCard_query_4vfmkN on Query {\n  dbTableStats {\n    numBytes\n  }\n  dbStorageCapacityBytes\n  spanCountTimeSeries(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig) {\n    data {\n      timestamp\n      totalCount\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "d104d795de970d3a1a85278a149474f8";

export default node;
