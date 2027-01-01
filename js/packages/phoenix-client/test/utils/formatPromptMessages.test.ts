import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import type { TextPart } from "../../src/schemas/llm/phoenixPrompt/messagePartSchemas";
import type { PromptChatMessage } from "../../src/types/prompts";
import {
  formatPromptMessages,
  PromptTemplateFormatError,
} from "../../src/utils/formatPromptMessages";

type SharedMustacheCase = {
  id: string;
  template: string;
  variables: Record<string, unknown>;
  expected_output?: string;
  expected_error?: boolean;
  skip?: Partial<Record<"server" | "python_client" | "ts_client", string>>;
};

const SHARED_MUSTACHE_CASES_URL = new URL(
  "../../../../../tests/unit/utilities/mustache_render_cases.json",
  import.meta.url
);

const sharedMustacheCases = (
  JSON.parse(readFileSync(SHARED_MUSTACHE_CASES_URL, "utf8")) as {
    cases: SharedMustacheCase[];
  }
).cases;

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

    it("should insert triple-brace tags without escaping", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: "Hello {{name}}, use {{{markup}}} and {{markup}}",
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        name: "World",
        markup: "<b>&</b>",
      });
      expect(formatted?.[0]?.content).toEqual(
        "Hello World, use <b>&</b> and <b>&</b>"
      );
    });

    it("should read nested values with dotted names", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "Answer {{ input.query }}" },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        input: { query: "hello" },
      });
      expect(formatted?.[0]?.content).toEqual("Answer hello");
    });

    it("should not render template syntax inside a variable value", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "{{ question }}" },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        question: "What does {{ answer }} mean?",
        answer: "42",
      });
      expect(formatted?.[0]?.content).toEqual("What does {{ answer }} mean?");
    });

    it("should render sections and inverted sections", () => {
      const messages: PromptChatMessage[] = [
        {
          role: "user",
          content: "{{#items}}[{{name}}]{{/items}}{{^empty}}none{{/empty}}",
        },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        items: [{ name: "a" }, { name: "b" }],
        empty: [],
      });
      expect(formatted?.[0]?.content).toEqual("[a][b]none");
    });

    it("should render a missing nested key as an empty string", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "[{{ input.missing }}]" },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {
        input: { query: "hello" },
      });
      expect(formatted?.[0]?.content).toEqual("[]");
    });

    it("should render partials as empty strings", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "a{{> toString}}{{> secret}}b" },
      ];

      const formatted = formatPromptMessages("MUSTACHE", messages, {});
      expect(formatted?.[0]?.content).toEqual("ab");
    });

    it("should throw when a top-level variable is missing", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "{{ input.query }} {{ toString }}" },
      ];

      expect(() => formatPromptMessages("MUSTACHE", messages, {})).toThrow(
        "Missing template variable(s): input, toString"
      );
    });

    it("should not fill a dotted tag from a flat dotted key", () => {
      const messages: PromptChatMessage[] = [
        { role: "user", content: "{{ input.query }}" },
      ];

      expect(() =>
        formatPromptMessages("MUSTACHE", messages, { "input.query": "hello" })
      ).toThrow("Missing template variable(s): input");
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

    it("should keep placeholders inside variable values as text", () => {
      const formatted = formatPromptMessages(
        "F_STRING",
        [{ role: "user", content: "Q: {question} A: {answer}" }],
        { question: "Is {answer} right?", answer: "42" }
      );
      expect(formatted?.[0]?.content).toEqual("Q: Is {answer} right? A: 42");
    });

    it("should match variable names with RegExp characters literally", () => {
      const formatted = formatPromptMessages(
        "F_STRING",
        [{ role: "user", content: "{a.b} {aXb} {c(}" }],
        { "a.b": "dot", "c(": "paren" }
      );
      expect(formatted?.[0]?.content).toEqual("dot {aXb} paren");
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

describe("formatPromptMessages Mustache data access", () => {
  const renderMustacheText = ({
    template,
    variables,
  }: {
    template: string;
    variables: Record<string, unknown>;
  }) =>
    formatPromptMessages(
      "MUSTACHE",
      [{ role: "user", content: template }],
      variables
    )[0]?.content;

  it("does not run getters or call methods on objects in variables", () => {
    const calls: string[] = [];
    const record = {
      name: "plain",
      get secret() {
        calls.push("secret");
        return "leaked";
      },
      wipe() {
        calls.push("wipe");
        return "wiped";
      },
    };
    const rendered = renderMustacheText({
      template:
        "[{{ record.name }}][{{ record.secret }}][{{#record.wipe}}x{{/record.wipe}}]",
      variables: { record },
    });
    expect(calls).toEqual([]);
    expect(rendered).not.toContain("leaked");
    expect(rendered).not.toContain("wiped");
  });

  it("renders objects and arrays of objects in plain tags and sections", () => {
    expect(
      renderMustacheText({
        template: "[{{ o }}][{{ list }}][{{#list}}<{{.}}>{{/list}}][{{ o.a }}]",
        variables: { o: { a: 1 }, list: [1, { b: 2 }] },
      })
    ).toBe("[[object Object]][1,[object Object]][<1><[object Object]>][1]");
  });

  it("renders a class instance as its string instead of reading its fields", () => {
    class Repository {
      token = "hidden";
      toString() {
        return "repository";
      }
    }
    expect(
      renderMustacheText({
        template: "[{{ repo }}][{{ repo.token }}]",
        variables: { repo: new Repository() },
      })
    ).toBe("[repository][]");
  });
});

describe("formatPromptMessages shared Mustache cases", () => {
  const casesToRun = sharedMustacheCases.filter(
    (sharedCase) => !sharedCase.skip?.ts_client
  );
  const casesToSkip = sharedMustacheCases.filter(
    (sharedCase) => sharedCase.skip?.ts_client
  );
  it.skip.each(casesToSkip)("$id: $skip.ts_client", () => {});
  it.each(casesToRun)("$id", (sharedCase) => {
    const renderTemplate = () =>
      formatPromptMessages(
        "MUSTACHE",
        [{ role: "user", content: sharedCase.template }],
        sharedCase.variables
      )[0]?.content;
    if (sharedCase.expected_error) {
      expect(renderTemplate).toThrow(PromptTemplateFormatError);
    } else {
      expect(renderTemplate()).toBe(sharedCase.expected_output);
    }
  });
});
