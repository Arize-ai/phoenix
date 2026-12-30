import type OpenAI from "openai";
import invariant from "tiny-invariant";
import { assertType, describe, expect, it } from "vitest";

import { toOpenAI } from "../../../src/prompts/sdks/toOpenAI";
import { toSDK } from "../../../src/prompts/sdks/toSDK";
import type { PromptVersion } from "../../../src/types/prompts";
import { PromptTemplateFormatError } from "../../../src/utils/formatPromptMessages";
import {
  BASE_MOCK_PROMPT_VERSION,
  BASE_MOCK_PROMPT_VERSION_RESPONSE_FORMAT,
  BASE_MOCK_PROMPT_VERSION_TOOLS,
} from "./data";

type ChatCompletionCreateParams = Parameters<
  typeof OpenAI.prototype.chat.completions.create
>[0];

describe("toOpenAI type compatibility", () => {
  it("toOpenAI output should be assignable to OpenAI chat completion params", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
    } satisfies PromptVersion;

    const result = toOpenAI({ prompt: mockPrompt });

    expect(result).not.toBeNull();
    invariant(result, "Expected non-null result");

    assertType<ChatCompletionCreateParams>(result);
  });

  it("toSDK with openai should be assignable to OpenAI chat completion params", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
    };

    const result = toSDK({
      sdk: "openai",
      prompt: mockPrompt,
    });

    expect(result).not.toBeNull();
    invariant(result, "Expected non-null result");

    assertType<ChatCompletionCreateParams>(result);
  });

  it("should handle tools and response format type compatibility", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
      ...BASE_MOCK_PROMPT_VERSION_TOOLS,
      ...BASE_MOCK_PROMPT_VERSION_RESPONSE_FORMAT,
    } satisfies PromptVersion;

    const result = toSDK({
      sdk: "openai",
      prompt: mockPrompt,
    });

    expect(result).not.toBeNull();
    invariant(result, "Expected non-null result");

    assertType<ChatCompletionCreateParams>(result);
  });

  it.each([true, false, undefined])(
    "preserves response format strict=%s",
    (strict) => {
      const jsonSchema = {
        ...BASE_MOCK_PROMPT_VERSION_RESPONSE_FORMAT.response_format.json_schema,
        strict,
      };
      const prompt = {
        ...BASE_MOCK_PROMPT_VERSION,
        response_format: {
          type: "json_schema",
          json_schema: jsonSchema,
        },
      } satisfies PromptVersion;

      const result = toSDK({ sdk: "openai", prompt });

      expect(result?.response_format).toEqual({
        type: "json_schema",
        json_schema: jsonSchema,
      });
    }
  );

  it("should handle typed variables", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
    };

    // variables are still inferred, as normal
    // no type error occurs as long as variable is stringable
    toOpenAI({
      prompt: mockPrompt,
      variables: {
        question: true,
        answer: 42,
      },
    });

    // using toOpenAI should take a single generic argument
    toOpenAI<{ question: number }>({
      prompt: mockPrompt,
      variables: {
        question: 1,
      },
    });

    // using toSDK should take two generic arguments
    toSDK<"openai", { question: number }>({
      sdk: "openai",
      prompt: mockPrompt,
      variables: {
        question: 1,
      },
    });

    // This test just checks that the types are compatible
    // it will fail in pnpm type:check if the types break in the future
  });

  it("should handle complex message types", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
      tools: {
        type: "tools",
        tool_choice: { type: "zero_or_more" },
        tools: [
          {
            type: "function",
            function: {
              name: "edit_image",
              description: "edit an image",
              parameters: {
                type: "object",
                properties: {
                  image_url: {
                    type: "string",
                    description: "the url of the image to edit",
                  },
                  edit_type: {
                    type: "string",
                    description: "the type of edit to perform",
                  },
                },
              },
            },
          },
        ],
      },
      response_format: {
        type: "json_schema",
        json_schema: {
          name: "test",
          description: "test function",
          schema: {
            type: "object",
            properties: {},
          },
        },
      },
      template: {
        type: "chat",
        messages: [
          {
            role: "user",
            content: [{ type: "text", text: "Can you edit this image?" }],
          },
          {
            role: "ai",
            content: [
              { type: "text", text: "Yes I can edit this image" },
              {
                type: "tool_call",
                tool_call_id: "123",
                tool_call: {
                  type: "function",
                  name: "edit_image",
                  arguments: JSON.stringify({
                    image_url: "test.jpg",
                    edit_type: "blur",
                  }),
                },
              },
            ],
          },
          {
            role: "tool",
            content: [
              {
                type: "tool_result",
                tool_call_id: "123",
                tool_result: JSON.stringify({
                  new_image_url: "test_edited.jpg",
                }),
              },
            ],
          },
        ],
      },
    } satisfies PromptVersion;

    const result = toSDK({
      sdk: "openai",
      prompt: mockPrompt,
    });

    expect(result).not.toBeNull();
    invariant(result, "Expected non-null result");

    assertType<ChatCompletionCreateParams>(result);

    expect(result).toStrictEqual({
      messages: [
        {
          content: [
            {
              text: "Can you edit this image?",
              type: "text",
            },
          ],
          role: "user",
        },
        {
          content: [
            {
              text: "Yes I can edit this image",
              type: "text",
            },
          ],
          role: "assistant",
          tool_calls: [
            {
              function: {
                type: "function",
                name: "edit_image",
                arguments: '{"image_url":"test.jpg","edit_type":"blur"}',
              },
              type: "function",
              id: "123",
            },
          ],
        },
        {
          content: '{"new_image_url":"test_edited.jpg"}',
          role: "tool",
          tool_call_id: "123",
        },
      ],
      model: "gpt-4",
      response_format: {
        type: "json_schema",
        json_schema: {
          name: "test",
          description: "test function",
          schema: {
            type: "object",
            properties: {},
          },
        },
      },
      temperature: 0.7,
      tool_choice: "auto",
      tools: [
        {
          type: "function",
          function: {
            name: "edit_image",
            description: "edit an image",
            parameters: {
              type: "object",
              properties: {
                image_url: {
                  type: "string",
                  description: "the url of the image to edit",
                },
                edit_type: {
                  type: "string",
                  description: "the type of edit to perform",
                },
              },
            },
          },
        },
      ],
    });
  });

  it.each([
    ["azure_openai", "azure_openai"],
    ["deepseek", "deepseek"],
    ["xai", "xai"],
    ["ollama", "ollama"],
    ["cerebras", "cerebras"],
    ["fireworks", "fireworks"],
    ["groq", "groq"],
    ["moonshot", "moonshot"],
    ["perplexity", "perplexity"],
    ["together", "together"],
    ["zai", "zai"],
    ["meta", "meta"],
  ])(
    "forwards OpenAI-family invocation parameters from legacy %s discriminator",
    (type, contentKey) => {
      const mockPrompt = {
        ...BASE_MOCK_PROMPT_VERSION,
        invocation_parameters: {
          type,
          [contentKey]: {
            temperature: 0.2,
            max_completion_tokens: 128,
            top_p: 0.9,
          },
        },
      } as PromptVersion;

      const result = toOpenAI({ prompt: mockPrompt });

      expect(result).not.toBeNull();
      invariant(result, "Expected non-null result");

      expect(result.temperature).toBe(0.2);
      expect(result.max_completion_tokens).toBe(128);
      expect(result.top_p).toBe(0.9);
    }
  );

  it("sends extra_body fields as top-level request parameters", () => {
    const mockPrompt = {
      ...BASE_MOCK_PROMPT_VERSION,
      ...BASE_MOCK_PROMPT_VERSION_RESPONSE_FORMAT,
      invocation_parameters: {
        type: "openai",
        openai: {
          temperature: 0.2,
          extra_body: {
            chat_template_kwargs: { enable_thinking: false },
            response_format: { type: "json_object" },
          },
        },
      },
    } satisfies PromptVersion;

    const result = toOpenAI({ prompt: mockPrompt });

    expect(result).not.toBeNull();
    invariant(result, "Expected non-null result");

    expect(result).not.toHaveProperty("extra_body");
    expect(result).toMatchObject({
      temperature: 0.2,
      chat_template_kwargs: { enable_thinking: false },
    });
    expect(result.response_format).toEqual({ type: "json_object" });
  });
});

describe("toSDK with Mustache variables", () => {
  const mockPrompt = {
    ...BASE_MOCK_PROMPT_VERSION,
    template: {
      type: "chat",
      messages: [
        {
          role: "user",
          content: [{ type: "text", text: "Answer {{ input.query }}" }],
        },
      ],
    },
  } satisfies PromptVersion;

  it("should fill dotted names from nested variables", () => {
    const result = toSDK({
      sdk: "openai",
      prompt: mockPrompt,
      variables: { input: { query: "hello" } },
    });

    expect(result?.messages).toEqual([
      { role: "user", content: [{ type: "text", text: "Answer hello" }] },
    ]);
  });

  it.each(["openai", "anthropic", "ai"] as const)(
    "should throw for a missing variable with the %s SDK",
    (sdk) => {
      expect(() =>
        toSDK({
          sdk,
          prompt: mockPrompt,
          variables: { "input.query": "hello" },
        })
      ).toThrow(PromptTemplateFormatError);
    }
  );
});
