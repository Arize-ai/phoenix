/**
 * @generated SignedSource<<8cdcc9025fd2734aa03625a6774076d1>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
export type EvaluatorKind = "BUILTIN" | "CODE" | "DECISION" | "LLM";
import { FragmentRefs } from "relay-runtime";
export type AddDatasetEvaluatorMenu_codeEvaluatorTemplates$data = {
  readonly builtInEvaluators: ReadonlyArray<{
    readonly description: string | null;
    readonly id: string;
    readonly kind: EvaluatorKind;
    readonly name: string;
  }>;
  readonly " $fragmentType": "AddDatasetEvaluatorMenu_codeEvaluatorTemplates";
};
export type AddDatasetEvaluatorMenu_codeEvaluatorTemplates$key = {
  readonly " $data"?: AddDatasetEvaluatorMenu_codeEvaluatorTemplates$data;
  readonly " $fragmentSpreads": FragmentRefs<"AddDatasetEvaluatorMenu_codeEvaluatorTemplates">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [],
  "kind": "Fragment",
  "metadata": null,
  "name": "AddDatasetEvaluatorMenu_codeEvaluatorTemplates",
  "selections": [
    {
      "alias": null,
      "args": null,
      "concreteType": "BuiltInEvaluator",
      "kind": "LinkedField",
      "name": "builtInEvaluators",
      "plural": true,
      "selections": [
        {
          "alias": null,
          "args": null,
          "kind": "ScalarField",
          "name": "id",
          "storageKey": null
        },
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
          "kind": "ScalarField",
          "name": "description",
          "storageKey": null
        },
        {
          "alias": null,
          "args": null,
          "kind": "ScalarField",
          "name": "kind",
          "storageKey": null
        }
      ],
      "storageKey": null
    }
  ],
  "type": "Query",
  "abstractKey": null
};

(node as any).hash = "9e7943d620b3122b6651d1fb057c34ca";

export default node;
