/**
 * @generated SignedSource<<f14ffc6db763146c018df165733cea42>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderFragment } from 'relay-runtime';
export type AutomationRunStatus = "FAILED" | "RUNNING" | "SUCCEEDED" | "TIMED_OUT";
export type AutomationRunTrigger = "MANUAL" | "SCHEDULE";
import { FragmentRefs } from "relay-runtime";
export type AutomationRunHistory_run$data = {
  readonly agentSessionId: string | null;
  readonly error: string | null;
  readonly finishedAt: string | null;
  readonly id: string;
  readonly startedAt: string;
  readonly status: AutomationRunStatus;
  readonly summary: string | null;
  readonly traceId: string | null;
  readonly triggeredBy: AutomationRunTrigger;
  readonly " $fragmentType": "AutomationRunHistory_run";
};
export type AutomationRunHistory_run$key = {
  readonly " $data"?: AutomationRunHistory_run$data;
  readonly " $fragmentSpreads": FragmentRefs<"AutomationRunHistory_run">;
};

const node: ReaderFragment = {
  "argumentDefinitions": [],
  "kind": "Fragment",
  "metadata": null,
  "name": "AutomationRunHistory_run",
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
      "name": "status",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "triggeredBy",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "startedAt",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "finishedAt",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "summary",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "error",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "traceId",
      "storageKey": null
    },
    {
      "alias": null,
      "args": null,
      "kind": "ScalarField",
      "name": "agentSessionId",
      "storageKey": null
    }
  ],
  "type": "AutomationRun",
  "abstractKey": null
};

(node as any).hash = "6d7d568c10aa34d5754f0b33bd4e60f7";

export default node;
