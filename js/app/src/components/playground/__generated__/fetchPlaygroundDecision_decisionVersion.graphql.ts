/**
 * @generated SignedSource<<64460e777f67856a719f674785ed4175>>
 * @lightSyntaxTransform
 */

/* tslint:disable */
/* eslint-disable */
// @ts-nocheck

import { ReaderInlineDataFragment } from 'relay-runtime';
export type GenerativeProviderKey = "ANTHROPIC" | "AWS" | "AZURE_OPENAI" | "CEREBRAS" | "DEEPSEEK" | "FIREWORKS" | "GOOGLE" | "GROQ" | "META" | "MINIMAX" | "MOONSHOT" | "OLLAMA" | "OPENAI" | "OPENROUTER" | "PERPLEXITY" | "TOGETHER" | "TYPESAFE" | "XAI" | "ZAI";
export type PromptTemplateFormat = "F_STRING" | "MUSTACHE" | "NONE";
import { FragmentRefs } from "relay-runtime";
export type fetchPlaygroundDecision_decisionVersion$data = {
  readonly customProvider: {
    readonly id: string;
    readonly name: string;
  } | null;
  readonly decision: {
    readonly id: string;
    readonly name: string;
  };
  readonly id: string;
  readonly modelName: string;
  readonly modelProvider: GenerativeProviderKey;
  readonly questions: ReadonlyArray<{
    readonly __typename: "DecisionChoiceQuestion";
    readonly choices: ReadonlyArray<{
      readonly description: string | null;
      readonly value: string;
    }>;
    readonly instructions: string;
    readonly name: string;
  } | {
    readonly __typename: "DecisionPredicateQuestion";
    readonly criteria: {
      readonly false: string | null;
      readonly true: string | null;
    } | null;
    readonly instructions: string;
    readonly name: string;
  } | {
    readonly __typename: "DecisionScaleQuestion";
    readonly instructions: string;
    readonly levels: ReadonlyArray<{
      readonly description: string | null;
      readonly label: string;
    }>;
    readonly name: string;
  } | {
    // This will never be '%other', but we need some
    // value in case none of the concrete values match.
    readonly __typename: "%other";
  }>;
  readonly state: {
    readonly __typename: "DecisionJsonState";
    readonly json: any;
  } | {
    readonly __typename: "DecisionTextState";
    readonly text: string;
  } | {
    // This will never be '%other', but we need some
    // value in case none of the concrete values match.
    readonly __typename: "%other";
  };
  readonly templateFormat: PromptTemplateFormat;
  readonly " $fragmentType": "fetchPlaygroundDecision_decisionVersion";
};
export type fetchPlaygroundDecision_decisionVersion$key = {
  readonly " $data"?: fetchPlaygroundDecision_decisionVersion$data;
  readonly " $fragmentSpreads": FragmentRefs<"fetchPlaygroundDecision_decisionVersion">;
};

const node: ReaderInlineDataFragment = {
  "kind": "InlineDataFragment",
  "name": "fetchPlaygroundDecision_decisionVersion"
};

(node as any).hash = "e23ea806a096481946ec761e66691b9d";

export default node;
