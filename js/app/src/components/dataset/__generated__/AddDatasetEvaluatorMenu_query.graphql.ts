/**
 * @generated SignedSource<<bea0f4ffd93337ba49cfbe398d21ff9f>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type AddDatasetEvaluatorMenu_query$data = {
  readonly " $fragmentSpreads": FragmentRefs<"AddDatasetEvaluatorMenu_codeEvaluatorTemplates" | "AddDatasetEvaluatorMenu_llmEvaluatorTemplates">;
  readonly " $fragmentType": "AddDatasetEvaluatorMenu_query";
};
export type AddDatasetEvaluatorMenu_query$key = {
  readonly " $data"?: AddDatasetEvaluatorMenu_query$data;
  readonly " $fragmentSpreads": FragmentRefs<"AddDatasetEvaluatorMenu_query">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [],
  "kind": "Fragment",
  "metadata": null,
  "name": "AddDatasetEvaluatorMenu_query",
  "selections": [
    {
      "args": null,
      "kind": "FragmentSpread",
      "name": "AddDatasetEvaluatorMenu_codeEvaluatorTemplates"
    },
    {
      "args": null,
      "kind": "FragmentSpread",
      "name": "AddDatasetEvaluatorMenu_llmEvaluatorTemplates"
    }
  ],
  "type": "Query",
  "abstractKey": null
};

(node as any).hash = "de34311a42a8f61cdf6fcaefc52c30a8";

export default node;
