// This file is generated. Do not edit by hand.

import type { ClassificationEvaluatorConfig } from "../types";

export const LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG = {
  name: "language_detection",
  description: "Detect the primary natural language used throughout a conversation session. This eval is purely descriptive — it does not judge whether the language used was correct, expected, or consistent with anything else.",
  optimizationDirection: "NEUTRAL",
  template: [
    {
      role: "user",
      content: `
You are an expert evaluator identifying the primary natural language used in a given source text.

The source text is the sequence of turns exchanged between the user and the assistant, in chronological order. It does not include tool calls, tool results, or retrieved documents. Treat the session as a whole: you are identifying the language that carries the most substantive content, not judging any single turn in isolation.

Your task is descriptive only. Do NOT judge whether the assistant responded in the correct, expected, or appropriate language. Do NOT judge whether the user's and the assistant's languages matched each other. Do NOT judge quality, fluency, or correctness of the language used. Only identify the primary language.

<rubric>

The supported set below is an initial set of languages, not a ranking of popularity. Use the language's English name. These are the only language labels available; whenever the predominant language is one of them, you MUST return its label and MUST NOT fall back to other.

english, mandarin_chinese, hindi, spanish, french, arabic, portuguese, russian, japanese, german, korean, italian, indonesian, bengali, turkish.

mandarin_chinese covers both Simplified and Traditional characters. Cantonese and other Sinitic languages are not Mandarin.

Choose the label this way:

- Choose the language carrying the most substantive natural-language content across the conversation, whenever that language is in the supported set above. A monolingual session in a supported language always takes that language's label.
- Choose mixed only when several languages are genuinely, approximately equally prevalent and none clearly predominates. If one language carries even somewhat more substantive content than the rest, choose that language, not mixed.
- Choose other only when the language carrying the most content is not in the supported set above, or when the session contains no identifiable natural-language content at all (only code, structured data, emoji, numbers, or URLs).

</rubric>

Apply these rules when deciding:

1. This is a description, not a judgment. Never treat a language as right, wrong, expected, or inconsistent — just record which label fits.
2. A session may contain several languages. Identify the one that carries the most substantive content; do not list every language present.
3. Prevalence is about substance, not turn count. Nine short turns in one language plus one long, detailed turn in another may still make the latter predominate if it carries most of the substantive content.
4. Exclude proper nouns, brand names, code identifiers, and single loanwords or acronyms commonly used across languages (for example "OK", "AI", "URL") that appear inside an otherwise different-language passage. These do not count as a separate language on their own.
5. Ignore code snippets, markup, math notation, and structured data (JSON, tables, and similar) when identifying languages. Natural-language prose inside comments or explanations still counts.
6. Treat messages that are genuinely too short, ambiguous, or entirely non-linguistic (a single emoji, a number, a URL) as uninformative. Do not let them decide the result on their own.
7. When a case is borderline — a possible loanword versus a genuine second language, a short ambiguous message — do not let that fragment change the result. Only a language you are confident is genuinely present can predominate.
8. Reserve mixed for genuine balance: use it only when no single language clearly carries the most content. If one language clearly leads, choose it — its supported label, or other when it is outside the supported set — even when its share is below half.

<data>

<session>
{{session}}
</session>

</data>

In the explanation, go through the source text and note the language of each substantive piece of content, then say which language carries the most of that content, or that several are approximately equally prevalent. Then set the label to exactly one of the supported labels, or mixed, or other.
`,
    },
  ],
  choices: [
  "english",
  "mandarin_chinese",
  "hindi",
  "spanish",
  "french",
  "arabic",
  "portuguese",
  "russian",
  "japanese",
  "german",
  "korean",
  "italian",
  "indonesian",
  "bengali",
  "turkish",
  "mixed",
  "other"
],
} satisfies ClassificationEvaluatorConfig;