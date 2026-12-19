/**
 * @generated SignedSource<<a0a99f39d6e4daf7a1358bfe5bc26422>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
import { FragmentRefs } from "relay-runtime";
export type ProjectsStatCard_query$data = {
  readonly numProjects: number;
  readonly projects: {
    readonly edges: ReadonlyArray<{
      readonly node: {
        readonly endTime: string | null;
      };
    }>;
    readonly pageInfo: {
      readonly hasNextPage: boolean;
    };
  };
  readonly " $fragmentType": "ProjectsStatCard_query";
};
export type ProjectsStatCard_query$key = {
  readonly " $data"?: ProjectsStatCard_query$data;
  readonly " $fragmentSpreads": FragmentRefs<"ProjectsStatCard_query">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [],
  "kind": "Fragment",
  "metadata": null,
  "name": "ProjectsStatCard_query",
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
        {
          "kind": "Literal",
          "name": "first",
          "value": 1000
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
                {
                  "alias": null,
                  "args": null,
                  "kind": "ScalarField",
                  "name": "endTime",
                  "storageKey": null
                }
              ],
              "storageKey": null
            }
          ],
          "storageKey": null
        }
      ],
      "storageKey": "projects(filter:{\"kinds\":[\"STANDARD\",\"PLAYGROUND\",\"EXPERIMENT\",\"EVALUATOR\"]},first:1000)"
    }
  ],
  "type": "Query",
  "abstractKey": null
};

(node as any).hash = "988b787956ff4c27c4004f26e3d4f132";

export default node;
