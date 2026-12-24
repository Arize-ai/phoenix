/**
 * @generated SignedSource<<4cb1e7f96848b6546ab8b152004e8f7f>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type ProjectsPageProjectMetricsFragment$data = {
  readonly latencyMsP50: number | null;
  readonly sessionCount: number;
  readonly traceCount: number;
  readonly " $fragmentType": "ProjectsPageProjectMetricsFragment";
};
export type ProjectsPageProjectMetricsFragment$key = {
  readonly " $data"?: ProjectsPageProjectMetricsFragment$data;
  readonly " $fragmentSpreads": FragmentRefs<"ProjectsPageProjectMetricsFragment">;
};

const node: ReaderFragment = (function(){
var v0 = {
  "kind": "Variable",
  "name": "timeRange",
  "variableName": "timeRange"
},
v1 = [
  (v0/*:: as any*/)
];
return {
  "argumentDefinitions": [
    {
      "defaultValue": null,
      "kind": "LocalArgument",
      "name": "timeRange"
    }
  ],
  "kind": "Fragment",
  "metadata": null,
  "name": "ProjectsPageProjectMetricsFragment",
  "selections": [
    {
      "alias": null,
      "args": (v1/*:: as any*/),
      "kind": "ScalarField",
      "name": "traceCount",
      "storageKey": null
    },
    {
      "alias": null,
      "args": (v1/*:: as any*/),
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
        (v0/*:: as any*/)
      ],
      "kind": "ScalarField",
      "name": "latencyMsQuantile",
      "storageKey": null
    }
  ],
  "type": "Project",
  "abstractKey": null
};
})();

(node as any).hash = "e96b20052c94218b69a326d30a1af486";

export default node;
