/**
 * @generated SignedSource<<6ce35841b515e9c19f31bef5a32a25b8>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ConcreteRequest } from 'relay-runtime';
export type AgentEffortLevel = "HIGH" | "LOW" | "MEDIUM";
export type ModelProvider = "ANTHROPIC" | "AWS" | "AZURE_OPENAI" | "CEREBRAS" | "DEEPSEEK" | "FIREWORKS" | "GOOGLE" | "GROQ" | "META" | "MINIMAX" | "MOONSHOT" | "OLLAMA" | "OPENAI" | "PERPLEXITY" | "TOGETHER" | "TYPESAFE" | "XAI" | "ZAI";
export type CreateAutomationInput = {
  cronExpression: string;
  description?: string | null;
  effortLevel?: AgentEffortLevel | null;
  enabled?: boolean;
  instructions: string;
  model: AgentModelSelectionInput;
  name: string;
  projectId?: string | null;
  readOnly?: boolean;
  reuseSession?: boolean;
  timeZone?: string;
  timeoutSeconds?: number;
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
export type NewAutomationPageMutation$variables = {
  input: CreateAutomationInput;
};
export type NewAutomationPageMutation$data = {
  readonly createAutomation: {
    readonly automation: {
      readonly id: string;
      readonly name: string;
    };
  };
};
export type NewAutomationPageMutation = {
  response: NewAutomationPageMutation$data;
  variables: NewAutomationPageMutation$variables;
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
    "name": "createAutomation",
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
            "name": "name",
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
    "name": "NewAutomationPageMutation",
    "selections": (v1/*:: as any*/),
    "type": "Mutation",
    "abstractKey": null
  },
  "kind": "Request",
  "operation": {
    "argumentDefinitions": (v0/*:: as any*/),
    "kind": "Operation",
    "name": "NewAutomationPageMutation",
    "selections": (v1/*:: as any*/)
  },
  "params": {
    "cacheID": "534e714c4f675bd9c0b597e1ba49422b",
    "id": null,
    "metadata": {},
    "name": "NewAutomationPageMutation",
    "operationKind": "mutation",
    "text": "mutation NewAutomationPageMutation(\n  $input: CreateAutomationInput!\n) {\n  createAutomation(input: $input) {\n    automation {\n      id\n      name\n    }\n  }\n}\n"
  }
};
})();

(node as any).hash = "5f04cd04b70e8b1ac43e831997d0b99f";

export default node;
