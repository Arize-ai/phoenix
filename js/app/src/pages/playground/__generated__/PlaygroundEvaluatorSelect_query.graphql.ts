/**
 * @generated SignedSource<<9ed053f613d67fe3628dd596ab50dc47>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type PlaygroundEvaluatorSelect_query$data = {
  readonly " $fragmentSpreads": FragmentRefs<"AddDatasetEvaluatorMenu_codeEvaluatorTemplates" | "AddDatasetEvaluatorMenu_llmEvaluatorTemplates">;
  readonly " $fragmentType": "PlaygroundEvaluatorSelect_query";
};
export type PlaygroundEvaluatorSelect_query$key = {
  readonly " $data"?: PlaygroundEvaluatorSelect_query$data;
  readonly " $fragmentSpreads": FragmentRefs<"PlaygroundEvaluatorSelect_query">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [],
  "kind": "Fragment",
  "metadata": null,
  "name": "PlaygroundEvaluatorSelect_query",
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

(node as any).hash = "364c74b53df36f34b01e61b2ff7131aa";

export default node;
