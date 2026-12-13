import { describe, expect, it } from "vitest";

import type { TextPart } from "../../src/schemas/llm/phoenixPrompt/messagePartSchemas";
import type { PromptChatMessage } from "../../src/types/prompts";
import { formatPromptMessages } from "../../src/utils/formatPromptMessages";

describe("formatPromptMessages", () => {
  it("should only format TextPart content", () => {
    const messages: PromptChatMessage[] = [
      {
        role: "user",
        content: [{ type: "text", text: "Hello {{name}}" } as TextPart],
      },
    ];

    const formatted = formatPromptMessages("MUSTACHE", messages, {
      name: "World",
    });
    expect(formatted?.[0]?.content?.[0]).toEqual({
      type: "text",
      text: "Hello World",
    });
  });

  describe("MUSTACHE format", () => {
    it("should preserve dollar signs in variable values", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: "Question: {{question}}",
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        question: "What does echo $$ print in Bash?",
      });
      expect(formatted?.[0]?.content).toEqual(
        "Question: What does echo $$ print in Bash?"
      );
    });

    it("should replace single variable", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "Hello {{name}}" }],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World",
      });
    });

    it("should replace multiple variables", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "{{greeting}} there, {{name}}!",
            },
          ],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        greeting: "Hello",
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello there, World!",
      });
    });

    it("should support string content", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: "Hello {{firstName}} {{lastName}}",
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        firstName: "John",
        lastName: "Doe",
      });
      expect(formatted?.[0]?.content).toEqual("Hello John Doe");
    });

    it("should replace multiple instances of same variable", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "{{name}}, {{name}}!" }],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "World, World!",
      });
    });

    it("should render triple-brace and ampersand tags without HTML escaping", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "Hello {{name}}, use {{{raw}}} and {{& raw}} {{name}}",
            },
          ],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
        raw: "<b>bold</b>",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World, use <b>bold</b> and <b>bold</b> World",
      });
    });

    it("should preserve literal double braces when delimiters are changed", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "{{=<% %>=}}Hello <%name%>, use {{literal}} <%name%>",
            },
          ],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World, use {{literal}} World",
      });
    });

    it("should ignore whitespace in variable names", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "Hello {{ name }}! {{name}} is a good name!",
            },
          ],
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World! World is a good name!",
      });
    });

    describe("parity with Phoenix server and Python SDK", () => {
      it.each([
        {
          name: "dotted name with spaces",
          template: "{{ input.query }}",
          variables: { input: { query: "hello" } },
          expected: "hello",
        },
        {
          name: "dotted name without spaces",
          template: "{{input.query}}",
          variables: { input: { query: "hello" } },
          expected: "hello",
        },
        {
          name: "deep dotted name",
          template: "{{ user.address.city }}",
          variables: { user: { address: { city: "Boston" } } },
          expected: "Boston",
        },
        {
          name: "multiple dotted names under the same root",
          template: "{{ input.role }}: {{ input.query }}",
          variables: { input: { role: "user", query: "hello" } },
          expected: "user: hello",
        },
        {
          name: "missing leaf under an existing root renders empty",
          template: "Hello {{ input.missing }}!",
          variables: { input: { query: "hello" } },
          expected: "Hello !",
        },
        {
          name: "flat dotted key does not match dotted-name lookup",
          template: "{{ input.query }}",
          variables: { "input.query": "hello" },
          expected: "",
        },
        {
          name: "nested lookup takes precedence over flat dotted key",
          template: "{{ input.query }}",
          variables: { "input.query": "flat", input: { query: "nested" } },
          expected: "nested",
        },
        {
          name: "preserves literal mustache tags in first value",
          template: "{{ first }} {{ second }}",
          variables: { first: "{{ second }}", second: "world" },
          expected: "{{ second }} world",
        },
        {
          name: "preserves literal mustache tags independent of key order",
          template: "{{ first }} {{ second }}",
          variables: { second: "world", first: "{{ second }}" },
          expected: "{{ second }} world",
        },
        {
          name: "preserves mutually referencing literal mustache tags",
          template: "{{ first }} and {{ second }}",
          variables: { first: "{{ second }}", second: "{{ first }}" },
          expected: "{{ second }} and {{ first }}",
        },
        {
          name: "preserves literal mustache tags inside nested values",
          template: "{{ input.query }} | {{ other }}",
          variables: {
            input: { query: "literal {{ other }} here" },
            other: "replaced",
          },
          expected: "literal {{ other }} here | replaced",
        },
        {
          name: "preserves self-referencing literal mustache tags",
          template: "{{ text }}",
          variables: { text: "Use {{ text }} syntax" },
          expected: "Use {{ text }} syntax",
        },
        {
          name: "does not HTML-escape special characters",
          template: "{{ code }}",
          variables: {
            code: "if (a < b && c > d) { return \"x\" + 'y'; }",
          },
          expected: "if (a < b && c > d) { return \"x\" + 'y'; }",
        },
        {
          name: "renders list sections",
          template: "{{#items}}- {{name}}\n{{/items}}",
          variables: { items: [{ name: "alpha" }, { name: "beta" }] },
          expected: "- alpha\n- beta\n",
        },
        {
          name: "renders inverted sections when empty",
          template: "{{#items}}{{name}}{{/items}}{{^items}}none{{/items}}",
          variables: { items: [] },
          expected: "none",
        },
        {
          name: "renders inverted sections when root variable is missing",
          template: "{{^items}}none{{/items}}",
          variables: {},
          expected: "none",
        },
        {
          name: "renders sections with dotted paths",
          template: "{{#output.tools}}{{name}} {{/output.tools}}",
          variables: {
            output: { tools: [{ name: "search" }, { name: "calc" }] },
          },
          expected: "search calc ",
        },
        {
          name: "ignores mustache comments",
          template: "{{! ignore this }}{{ name }}",
          variables: { name: "Ada" },
          expected: "Ada",
        },
        {
          name: "treats backslash-prefixed tags as normal mustache tags",
          template: "\\{{ hello }}",
          variables: { hello: "world" },
          expected: "\\world",
        },
        {
          name: "renders primitive numbers, booleans, and custom toString values",
          template: "{{ count }} {{ isEnabled }} {{ custom }}",
          variables: {
            count: 0,
            isEnabled: false,
            custom: { toString: () => "custom-value" },
          },
          expected: "0 false custom-value",
        },
      ])("$name", ({ template, variables, expected }) => {
        const messages: PromptChatMessage[] = [
          {
            role: "user",
            content: [{ type: "text", text: template }],
          },
        ];

        const formatted = formatPromptMessages("MUSTACHE", messages, variables);
        expect(formatted?.[0]?.content?.[0]).toEqual({
          type: "text",
          text: expected,
        });
      });
    });
  });

  describe("F_STRING format", () => {
    it("should preserve replacement patterns in variable values", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "Question: {question}" }],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        question: "What does '$&' mean in String.replace?",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Question: What does '$&' mean in String.replace?",
      });
    });

    it("should replace single variable", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "Hello {name}" }],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World",
      });
    });

    it("should replace multiple variables", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "{greeting} there, {name}!" }],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        greeting: "Hello",
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello there, World!",
      });
    });

    it("should support string content", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: "Hello {firstName} {lastName}",
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        firstName: "John",
        lastName: "Doe",
      });
      expect(formatted?.[0]?.content).toEqual("Hello John Doe");
    });

    it("should replace multiple instances of same variable", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [{ type: "text", text: "{name}, {name}!" }],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "World, World!",
      });
    });

    it("should handle escaped fstring syntax", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "Hello {name}, use {{escaped}} {name}",
            },
          ],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World, use {{escaped}} World",
      });
    });

    it("should ignore whitespace in variable names", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: [
            { type: "text", text: "Hello { name }! {name} is a good name!" },
          ],
        },
      ];

      const formatted = formatPromptMessages("F_STRING", messages, {
        name: "World",
      });
      expect(formatted?.[0]?.content?.[0]).toEqual({
        type: "text",
        text: "Hello World! World is a good name!",
      });
    });
  });

  it("should not modify text when format is NONE", () => {
    const messages: PromptChatMessage[] = [
      {
        role: "user",
        content: [{ type: "text", text: "Hello {name} {{name}}" }],
      },
      {
        role: "ai",
        content: [{ type: "text", text: "Hello {name} {{name}}" }],
      },
    ];

    const formatted = formatPromptMessages("NONE", messages, {
      name: "World",
    });
    expect(formatted?.[0]?.content?.[0]).toEqual({
      type: "text",
      text: "Hello {name} {{name}}",
    });
    expect(formatted?.[1]?.content?.[0]).toEqual({
      type: "text",
      text: "Hello {name} {{name}}",
    });
  });
});
