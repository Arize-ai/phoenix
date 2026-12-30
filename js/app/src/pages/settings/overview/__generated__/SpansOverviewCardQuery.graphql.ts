/**
 * @generated SignedSource<<7672502e73a029f6fdac0010dfda1803>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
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
export type SpansOverviewCardQuery$variables = {
  timeBinConfig: TimeBinConfig;
  timeRange: TimeRange;
};
export type SpansOverviewCardQuery$data = {
  readonly spanCountTimeSeries: {
    readonly data: ReadonlyArray<{
      readonly timestamp: string;
      readonly totalCount: number | null;
    }>;
  };
};
export type SpansOverviewCardQuery = {
  response: SpansOverviewCardQuery$data;
  variables: SpansOverviewCardQuery$variables;
};

const node: ConcreteRequest = (function(){
var v0 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "timeBinConfig"
},
v1 = {
  "defaultValue": null,
  "kind": "LocalArgument",
  "name": "timeRange"
},
v2 = [
  {
    "alias": null,
    "args": [
      {
        "kind": "Variable",
        "name": "timeBinConfig",
        "variableName": "timeBinConfig"
      },
      {
        "kind": "Variable",
        "name": "timeRange",
        "variableName": "timeRange"
      }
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
  }
];
return {
  "fragment": {
    "argumentDefinitions": [
      (v0/*:: as any*/),
      (v1/*:: as any*/)
    ],
    "kind": "Fragment",
    "metadata": null,
    "name": "SpansOverviewCardQuery",
    "selections": (v2/*:: as any*/),
    "type": "Query",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": [
      (v1/*:: as any*/),
      (v0/*:: as any*/)
    ],
    "kind": "Operation",
    "name": "SpansOverviewCardQuery",
    "selections": (v2/*:: as any*/)
  },
  "params": {
    "cacheID": "34b576b7710d87b1ea50704952c14acd",
    "id": null,
    "metadata": {},
    "name": "SpansOverviewCardQuery",
    "operationKind": "query",
    "text": "query SpansOverviewCardQuery(\n  $timeRange: TimeRange!\n  $timeBinConfig: TimeBinConfig!\n) {\n  spanCountTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {\n    data {\n      timestamp\n      totalCount\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "af42a09e821fa14f084cb7858665580d";

export default node;
