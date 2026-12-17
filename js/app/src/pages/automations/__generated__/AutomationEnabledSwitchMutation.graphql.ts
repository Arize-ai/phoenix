/**
 * @generated SignedSource<<89ef69992de06be6186e31c44da5e013>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type AgentEffortLevel = "HIGH" | "LOW" | "MEDIUM";
export type ModelProvider = "ANTHROPIC" | "AWS" | "AZURE_OPENAI" | "CEREBRAS" | "DEEPSEEK" | "FIREWORKS" | "GOOGLE" | "GROQ" | "META" | "MINIMAX" | "MOONSHOT" | "OLLAMA" | "OPENAI" | "PERPLEXITY" | "TOGETHER" | "TYPESAFE" | "XAI" | "ZAI";
export type PatchAutomationInput = {
  cronExpression?: string | null;
  description?: string | null;
  effortLevel?: AgentEffortLevel | null;
  enabled?: boolean | null;
  id: string;
  instructions?: string | null;
  model?: AgentModelSelectionInput | null;
  name?: string | null;
  projectId?: string | null;
  readOnly?: boolean | null;
  reuseSession?: boolean | null;
  timeZone?: string | null;
  timeoutSeconds?: number | null;
  webhookUrl?: string | null;
};
export type AgentModelSelectionInput = {
  builtin?: never;
  custom: AgentCustomProviderModelSelectionInput;
} | {
  builtin: AgentBuiltinProviderModelSelectionInput;
  custom?: never;
};
export type AgentCustomProviderModelSelectionInput = {
  modelName: string;
  providerId: string;
};
export type AgentBuiltinProviderModelSelectionInput = {
  modelName: string;
  provider: ModelProvider;
};
export type AutomationEnabledSwitchMutation$variables = {
  input: PatchAutomationInput;
};
export type AutomationEnabledSwitchMutation$data = {
  readonly patchAutomation: {
    readonly automation: {
      readonly enabled: boolean;
      readonly id: string;
      readonly nextRunAt: string | null;
    };
  };
};
export type AutomationEnabledSwitchMutation = {
  response: AutomationEnabledSwitchMutation$data;
  variables: AutomationEnabledSwitchMutation$variables;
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
    "concreteType": "AutomationMutationPayload",
    "kind": "LinkedField",
    "name": "patchAutomation",
    "plural": false,
    "selections": [
      {
        "alias": null,
        "args": null,
        "concreteType": "Automation",
        "kind": "LinkedField",
        "name": "automation",
        "plural": false,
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
            "name": "enabled",
            "storageKey": null
          },
          {
            "alias": null,
            "args": null,
            "kind": "ScalarField",
            "name": "nextRunAt",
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
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Fragment",
    "metadata": null,
    "name": "AutomationEnabledSwitchMutation",
    "selections": (v1/*:: as any*/),
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "AutomationEnabledSwitchMutation",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "e7dabdf6865bc667c96f356e630582da",
    "id": null,
    "metadata": {},
    "name": "AutomationEnabledSwitchMutation",
    "operationKind": "mutation",
    "text": "mutation AutomationEnabledSwitchMutation(\n  $input: PatchAutomationInput!\n) {\n  patchAutomation(input: $input) {\n    automation {\n      id\n      enabled\n      nextRunAt\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "fc1778ea07368eb76a30a23cd71ff08b";

export default node;
