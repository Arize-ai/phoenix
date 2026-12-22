/**
 * @generated SignedSource<<21d0af53546650c11fe7be93b8054196>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type SetAgentExcalidrawEnabledInput = {
  enabled: boolean;
};
export type SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation$variables = {
  input: SetAgentExcalidrawEnabledInput;
};
export type SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation$data = {
  readonly setAgentExcalidrawEnabled: {
    readonly enabled: boolean;
  };
};
export type SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation = {
  response: SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation$data;
  variables: SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation$variables;
};

const node: ConcreteRequest = (function(){
var v0 = [
  {
    "defaultValue": null,
    "kind": "LocalArgument",
    "name": "input"
  }
],
v1 = [
  {
    "alias": null,
    "args": [
      {
        "kind": "Variable",
        "name": "input",
        "variableName": "input"
      }
    ],
    "concreteType": "AgentExcalidrawEnabled",
    "kind": "LinkedField",
    "name": "setAgentExcalidrawEnabled",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "kind": "ScalarField",
        "name": "enabled",
        "storageKey": null
      }
    ],
    "storageKey": null
  }
];
return {
  "fragment": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation",
    "selections": (v1/*:: as any*/),
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "89c040339963bc65af54ed04299d5ac6",
    "id": null,
    "metadata": {},
    "name": "SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation",
    "operationKind": "mutation",
    "text": "mutation SettingsAgentsToolsTabSetAgentExcalidrawEnabledMutation(\n  $input: SetAgentExcalidrawEnabledInput!\n) {\n  setAgentExcalidrawEnabled(input: $input) {\n    enabled\n  }\n}\n"
  }
};
})();

(node as any).hash = "d68fb384c39af34bf057f211b7b544c4";

export default node;
