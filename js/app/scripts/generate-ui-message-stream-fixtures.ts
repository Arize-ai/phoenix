import { readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import {
  readUIMessageStream,
  UIMessageStreamError,
  type UIMessage,
  type UIMessageChunk,
} from "ai";
import * as ts from "typescript/unstable/ast";
import { API } from "typescript/unstable/sync";

type JsonPrimitive = boolean | number | string | null;
type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue };

type FixtureInput = {
  messageId: string;
  lastMessage: UIMessage | null;
  chunks: JsonValue[];
};

type FixtureError = {
  type: "UIMessageStreamError";
  chunkType: string;
  chunkId: string;
};

type Fixture = {
  upstreamTag: string;
  source: "upstream" | "phoenix";
  name: string;
  input: FixtureInput;
  writes: JsonValue[];
  throws?: FixtureError;
};

type ExtractedCase = {
  name: string;
  messageId: string;
  lastMessage: UIMessage | undefined;
  chunks: UIMessageChunk[];
};

const APP_DIRECTORY = resolve(process.cwd());
const REPOSITORY_DIRECTORY = resolve(APP_DIRECTORY, "../..");
const FIXTURE_DIRECTORY = join(
  REPOSITORY_DIRECTORY,
  "tests",
  "unit",
  "server",
  "agents",
  "fixtures",
  "ui_message_stream"
);
const UPSTREAM_SOURCE_PATH = join(
  FIXTURE_DIRECTORY,
  "process-ui-message-stream.test.ts"
);
const FIXTURES_PATH = join(FIXTURE_DIRECTORY, "fixtures.json");
const EXPECTED_MINIMUM_UPSTREAM_CASES = 59;
// Fixtures replay only the chunks, so upstream cases that pass a reducer
// option changing the reduced message cannot be reproduced and are skipped.
const UNREPLAYED_REDUCER_OPTIONS = new Set(["dataPartSchemas"]);

const PHOENIX_CASES: ExtractedCase[] = [
  {
    name: "Phoenix custom chunks > durable error part and standard error",
    messageId: "phoenix-error-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-error-message" },
      {
        type: "data-error",
        data: { errorText: "model failed" },
      },
      { type: "error", errorText: "model failed" },
    ],
  },
  {
    name: "Phoenix custom chunks > transient session and persistence events",
    messageId: "phoenix-transient-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-transient-message" },
      {
        type: "data-session-summary",
        data: "A generated title",
        transient: true,
      },
      {
        type: "data-transcript-persisted",
        data: { messageId: "phoenix-transient-message" },
        transient: true,
      },
    ],
  },
  {
    name: "Phoenix protocol passthrough > abort and done do not change the message",
    messageId: "phoenix-passthrough-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-passthrough-message" },
      { type: "abort", reason: "cancelled" },
      { type: "done" },
    ] as unknown as UIMessageChunk[],
  },
  {
    name: "Phoenix protocol coverage > source document",
    messageId: "phoenix-source-document-message",
    lastMessage: undefined,
    chunks: [
      {
        type: "source-document",
        sourceId: "document-1",
        mediaType: "text/plain",
        title: "Document",
        filename: "document.txt",
      },
    ],
  },
  {
    name: "Phoenix stream > interleaved preliminary subagent output",
    messageId: "phoenix-subagent-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-subagent-message" },
      { type: "start-step" },
      {
        type: "tool-input-available",
        toolCallId: "call-subagent-1",
        toolName: "call_subagent",
        input: { name: "Phoenix data", task: "Summarize latency" },
      },
      {
        type: "tool-output-available",
        toolCallId: "call-subagent-1",
        output: {
          summary: "Working",
          message: {
            id: "subagent-1",
            role: "assistant",
            parts: [{ type: "text", text: "Working" }],
          },
        },
        preliminary: true,
      },
      { type: "text-start", id: "parent-text" },
      {
        type: "text-delta",
        id: "parent-text",
        delta: "Parent response",
      },
      { type: "text-end", id: "parent-text" },
      { type: "finish-step" },
    ],
  },
  {
    name: "Phoenix stream > forced skill step before model output",
    messageId: "phoenix-forced-skill-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-forced-skill-message" },
      { type: "start-step" },
      {
        type: "tool-input-available",
        toolCallId: "load-skill-1",
        toolName: "load_skill",
        input: { name: "datasets" },
      },
      {
        type: "tool-output-available",
        toolCallId: "load-skill-1",
        output: "Dataset skill instructions",
      },
      { type: "finish-step" },
      { type: "start-step" },
      { type: "text-start", id: "model-text" },
      { type: "text-delta", id: "model-text", delta: "Done" },
      { type: "text-end", id: "model-text" },
      { type: "finish-step" },
    ],
  },
  {
    name: "Phoenix stream > typed assistant metadata",
    messageId: "phoenix-metadata-message",
    lastMessage: undefined,
    chunks: [
      { type: "start", messageId: "phoenix-metadata-message" },
      {
        type: "message-metadata",
        messageMetadata: {
          phoenix: {
            type: "assistant",
            sessionId: "session-1",
            usage: { requests: 1 },
          },
        },
      },
    ],
  },
  {
    name: "Phoenix stream > client tool continuation",
    messageId: "phoenix-continuation-message",
    lastMessage: {
      id: "phoenix-continuation-message",
      role: "assistant",
      parts: [
        {
          type: "tool-client_action",
          toolCallId: "client-tool-1",
          state: "input-available",
          input: { value: "before" },
        },
      ],
    },
    chunks: [
      { type: "start", messageId: "phoenix-continuation-message" },
      {
        type: "tool-output-available",
        toolCallId: "client-tool-1",
        output: { status: "accepted" },
      },
      { type: "start-step" },
      { type: "text-start", id: "continuation-text" },
      {
        type: "text-delta",
        id: "continuation-text",
        delta: "Continued",
      },
      { type: "text-end", id: "continuation-text" },
      { type: "finish-step" },
    ],
  },
];

function isJsonValue(value: unknown): value is JsonValue {
  if (
    value === null ||
    typeof value === "boolean" ||
    typeof value === "number" ||
    typeof value === "string"
  ) {
    return true;
  }
  if (Array.isArray(value)) {
    return value.every(isJsonValue);
  }
  if (typeof value === "object") {
    return Object.values(value).every(isJsonValue);
  }
  return false;
}

function getPropertyName({
  node,
  sourceFile,
  caseName,
}: {
  node: ts.PropertyName;
  sourceFile: ts.SourceFile;
  caseName: string;
}): string {
  if (
    ts.isIdentifier(node) ||
    ts.isStringLiteral(node) ||
    ts.isNumericLiteral(node)
  ) {
    return node.text;
  }
  throw new Error(
    `${caseName}: unsupported property name ${node.getText(sourceFile)}`
  );
}

// Resolves an identifier to the initializer of the nearest enclosing `const`
// of that name, innermost scope first. Declarations ending after the use are
// skipped (temporal dead zone).
function findConstInitializer({
  node,
}: {
  node: ts.Identifier;
}): ts.Expression | undefined {
  for (let scope = node.parent; scope != null; scope = scope.parent) {
    if (!ts.isBlock(scope) && !ts.isSourceFile(scope)) {
      continue;
    }
    for (const statement of scope.statements) {
      if (!ts.isVariableStatement(statement)) {
        continue;
      }
      const { declarationList } = statement;
      if ((declarationList.flags & ts.NodeFlags.Const) === 0) {
        continue;
      }
      for (const declaration of declarationList.declarations) {
        if (
          ts.isIdentifier(declaration.name) &&
          declaration.name.text === node.text &&
          declaration.initializer != null &&
          declaration.end <= node.pos
        ) {
          return declaration.initializer;
        }
      }
    }
  }
  return undefined;
}

/**
 * Resolve a test parameter or a literal constant without executing upstream code.
 * @param params - Literal evaluation context.
 * @param params.node - Identifier to resolve.
 * @param params.sourceFile - Parsed upstream test source.
 * @param params.caseName - Test name used in errors.
 * @param params.bindings - Values supplied by a parameterized test row.
 */
function evaluateIdentifier({
  node,
  sourceFile,
  caseName,
  bindings,
}: {
  node: ts.Identifier;
  sourceFile: ts.SourceFile;
  caseName: string;
  bindings: Readonly<Record<string, unknown>>;
}): unknown {
  if (Object.hasOwn(bindings, node.text)) {
    return bindings[node.text];
  }
  if (node.text === "undefined") {
    return undefined;
  }
  const initializer = findConstInitializer({ node });
  if (initializer == null) {
    throw new Error(`${caseName}: unresolved identifier ${node.text}`);
  }
  return evaluateLiteral({ node: initializer, sourceFile, caseName, bindings });
}

function evaluateLiteral({
  node,
  sourceFile,
  caseName,
  bindings = {},
}: {
  node: ts.Expression;
  sourceFile: ts.SourceFile;
  caseName: string;
  bindings?: Readonly<Record<string, unknown>>;
}): unknown {
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
    return node.text;
  }
  if (ts.isNumericLiteral(node)) {
    return Number(node.text);
  }
  if (node.kind === ts.SyntaxKind.TrueKeyword) {
    return true;
  }
  if (node.kind === ts.SyntaxKind.FalseKeyword) {
    return false;
  }
  if (node.kind === ts.SyntaxKind.NullKeyword) {
    return null;
  }
  if (ts.isIdentifier(node)) {
    return evaluateIdentifier({ node, sourceFile, caseName, bindings });
  }
  if (ts.isPrefixUnaryExpression(node)) {
    const operand = evaluateLiteral({
      node: node.operand,
      sourceFile,
      caseName,
      bindings,
    });
    if (typeof operand !== "number") {
      throw new Error(`${caseName}: unary operator requires a numeric literal`);
    }
    if (node.operator === ts.SyntaxKind.MinusToken) {
      return -operand;
    }
    if (node.operator === ts.SyntaxKind.PlusToken) {
      return operand;
    }
  }
  if (
    ts.isAsExpression(node) ||
    ts.isSatisfiesExpression(node) ||
    ts.isParenthesizedExpression(node)
  ) {
    return evaluateLiteral({
      node: node.expression,
      sourceFile,
      caseName,
      bindings,
    });
  }
  if (ts.isArrayLiteralExpression(node)) {
    return node.elements.map((element) => {
      if (ts.isSpreadElement(element) || ts.isOmittedExpression(element)) {
        throw new Error(
          `${caseName}: array spreads and omitted values are not literals`
        );
      }
      return evaluateLiteral({ node: element, sourceFile, caseName, bindings });
    });
  }
  if (ts.isObjectLiteralExpression(node)) {
    return evaluateObjectLiteral({ node, sourceFile, caseName, bindings });
  }
  throw new Error(
    `${caseName}: non-literal expression ${node.getText(sourceFile)}`
  );
}

function evaluateObjectLiteral({
  node,
  sourceFile,
  caseName,
  bindings,
}: {
  node: ts.ObjectLiteralExpression;
  sourceFile: ts.SourceFile;
  caseName: string;
  bindings: Readonly<Record<string, unknown>>;
}): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const property of node.properties) {
    // Shorthand property: the name doubles as the value expression.
    if (ts.isShorthandPropertyAssignment(property)) {
      const { name } = property;
      if (!ts.isIdentifier(name)) {
        throw new Error(
          `${caseName}: unsupported object member ${property.getText(sourceFile)}`
        );
      }
      result[name.text] = evaluateLiteral({
        node: name,
        sourceFile,
        caseName,
        bindings,
      });
      continue;
    }
    if (!ts.isPropertyAssignment(property)) {
      throw new Error(
        `${caseName}: unsupported object member ${property.getText(sourceFile)}`
      );
    }
    const name = getPropertyName({
      node: property.name,
      sourceFile,
      caseName,
    });
    result[name] = evaluateLiteral({
      node: property.initializer,
      sourceFile,
      caseName,
      bindings,
    });
  }
  return result;
}

function findCalls({
  root,
  functionName,
}: {
  root: ts.Node;
  functionName: string;
}): ts.CallExpression[] {
  const calls: ts.CallExpression[] = [];
  const visit = (node: ts.Node): void => {
    if (
      ts.isCallExpression(node) &&
      ts.isIdentifier(node.expression) &&
      node.expression.text === functionName
    ) {
      calls.push(node);
    }
    node.forEachChild(visit);
  };
  visit(root);
  return calls;
}

function passesUnreplayedReducerOption({ root }: { root: ts.Node }): boolean {
  return findCalls({ root, functionName: "processUIMessageStream" }).some(
    (reducerCall) =>
      reducerCall.arguments.some(
        (argument) =>
          ts.isObjectLiteralExpression(argument) &&
          argument.properties.some(
            (property) =>
              !ts.isSpreadAssignment(property) &&
              property.name != null &&
              ts.isIdentifier(property.name) &&
              UNREPLAYED_REDUCER_OPTIONS.has(property.name.text)
          )
      )
  );
}

function getContainingFunction({
  node,
  sourceFile,
}: {
  node: ts.Node;
  sourceFile: ts.SourceFile;
}): ts.FunctionLikeDeclaration {
  let parent: ts.Node | undefined = node.parent;
  while (parent != null) {
    if (
      ts.isArrowFunction(parent) ||
      ts.isFunctionExpression(parent) ||
      ts.isFunctionDeclaration(parent)
    ) {
      return parent;
    }
    parent = parent.parent;
  }
  throw new Error(
    `No containing function for ${node.getText(sourceFile).slice(0, 80)}`
  );
}

function getCaseName({
  node,
  sourceFile,
}: {
  node: ts.Node;
  sourceFile: ts.SourceFile;
}): string {
  const names: string[] = [];
  let parent: ts.Node | undefined = node;
  while (parent != null) {
    if (
      ts.isCallExpression(parent) &&
      ts.isIdentifier(parent.expression) &&
      ["describe", "it", "test"].includes(parent.expression.text)
    ) {
      const [name] = parent.arguments;
      if (name == null || !ts.isStringLiteral(name)) {
        throw new Error(
          `Non-literal test name around ${node.getText(sourceFile).slice(0, 80)}`
        );
      }
      names.unshift(name.text);
    }
    parent = parent.parent;
  }
  return names.join(" > ");
}

/**
 * Expand literal rows from an upstream `it.each` test.
 * @param params - Upstream test context.
 * @param params.containingFunction - Callback containing the stream constructor.
 * @param params.sourceFile - Parsed upstream test source.
 * @param params.caseName - Enclosing test and suite names.
 */
function getCaseContexts({
  containingFunction,
  sourceFile,
  caseName,
}: {
  containingFunction: ts.FunctionLikeDeclaration;
  sourceFile: ts.SourceFile;
  caseName: string;
}): { name: string; bindings: Readonly<Record<string, unknown>> }[] {
  const testCall = containingFunction.parent;
  if (
    !ts.isCallExpression(testCall) ||
    !ts.isCallExpression(testCall.expression) ||
    !ts.isPropertyAccessExpression(testCall.expression.expression) ||
    testCall.expression.expression.name.text !== "each"
  ) {
    return [{ name: caseName, bindings: {} }];
  }
  const [tableExpression] = testCall.expression.arguments;
  const [nameExpression] = testCall.arguments;
  const [parameter] = containingFunction.parameters;
  if (
    tableExpression == null ||
    nameExpression == null ||
    !ts.isStringLiteral(nameExpression) ||
    parameter == null ||
    containingFunction.parameters.length !== 1 ||
    (!ts.isObjectBindingPattern(parameter.name) &&
      !ts.isIdentifier(parameter.name))
  ) {
    throw new Error(`${caseName}: unsupported parameterized test`);
  }
  const rows = evaluateLiteral({
    node: tableExpression,
    sourceFile,
    caseName,
  });
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new Error(`${caseName}: expected a nonempty test table`);
  }
  const parameterName = parameter.name;
  if (ts.isIdentifier(parameterName)) {
    return rows.map((row: unknown) => {
      if (row != null && typeof row === "object") {
        throw new Error(
          `${caseName}: scalar test table rows must be primitives`
        );
      }
      const name = nameExpression.text.replace(/%s/g, String(row));
      return {
        name: `${caseName} > ${name}`,
        bindings: { [parameterName.text]: row },
      };
    });
  }
  const parameterBindings = parameterName.elements;
  return rows.map((row: unknown) => {
    if (typeof row !== "object" || row === null || Array.isArray(row)) {
      throw new Error(`${caseName}: test table rows must be objects`);
    }
    const values = row as Record<string, unknown>;
    const bindings: Record<string, unknown> = {};
    for (const binding of parameterBindings) {
      if (
        binding.name == null ||
        !ts.isIdentifier(binding.name) ||
        binding.dotDotDotToken != null ||
        binding.initializer != null
      ) {
        throw new Error(`${caseName}: unsupported test parameter binding`);
      }
      const propertyName = getPropertyName({
        node: binding.propertyName ?? binding.name,
        sourceFile,
        caseName,
      });
      if (!Object.hasOwn(values, propertyName)) {
        throw new Error(`${caseName}: missing test parameter ${propertyName}`);
      }
      bindings[binding.name.text] = values[propertyName];
    }
    const name = nameExpression.text.replace(
      /\$(\w+)/g,
      (_match, property: string) => {
        const value = values[property];
        if (typeof value !== "string" && typeof value !== "number") {
          throw new Error(
            `${caseName}: unsupported test name parameter ${property}`
          );
        }
        return String(value);
      }
    );
    return { name: `${caseName} > ${name}`, bindings };
  });
}

function extractCases({
  sourceFile,
}: {
  sourceFile: ts.SourceFile;
}): ExtractedCase[] {
  const streamCalls = findCalls({
    root: sourceFile,
    functionName: "createUIMessageStream",
  });
  if (streamCalls.length < EXPECTED_MINIMUM_UPSTREAM_CASES) {
    throw new Error(
      `Extracted ${streamCalls.length} upstream cases; expected at least ${EXPECTED_MINIMUM_UPSTREAM_CASES}`
    );
  }

  const names = new Set<string>();
  return streamCalls.flatMap((streamCall) => {
    const caseName = getCaseName({ node: streamCall, sourceFile });
    const containingFunction = getContainingFunction({
      node: streamCall,
      sourceFile,
    });
    if (passesUnreplayedReducerOption({ root: containingFunction })) {
      return [];
    }
    const stateCalls = findCalls({
      root: containingFunction,
      functionName: "createStreamingUIMessageState",
    });
    if (stateCalls.length !== 1) {
      throw new Error(
        `${caseName}: found ${stateCalls.length} state constructors; expected exactly one`
      );
    }

    const [chunksExpression] = streamCall.arguments;
    const [stateExpression] = stateCalls[0].arguments;
    if (chunksExpression == null || stateExpression == null) {
      throw new Error(`${caseName}: missing stream or state arguments`);
    }

    return getCaseContexts({ containingFunction, sourceFile, caseName }).map(
      ({ name, bindings }) => {
        if (!name || names.has(name)) {
          throw new Error(`Missing or duplicate upstream case name: ${name}`);
        }
        names.add(name);
        const chunks = evaluateLiteral({
          node: chunksExpression,
          sourceFile,
          caseName,
          bindings,
        });
        const state = evaluateLiteral({
          node: stateExpression,
          sourceFile,
          caseName,
          bindings,
        });
        if (!Array.isArray(chunks)) {
          throw new Error(
            `${caseName}: stream chunks must be an array literal`
          );
        }
        if (
          typeof state !== "object" ||
          state === null ||
          Array.isArray(state)
        ) {
          throw new Error(
            `${caseName}: state options must be an object literal`
          );
        }

        const stateOptions = state as Record<string, unknown>;
        if (typeof stateOptions.messageId !== "string") {
          throw new Error(`${caseName}: messageId must be a string literal`);
        }
        const lastMessage = stateOptions.lastMessage;
        if (
          lastMessage !== undefined &&
          (typeof lastMessage !== "object" ||
            lastMessage === null ||
            Array.isArray(lastMessage))
        ) {
          throw new Error(
            `${caseName}: lastMessage must be an object or undefined`
          );
        }

        return {
          name,
          messageId: stateOptions.messageId,
          lastMessage: lastMessage as UIMessage | undefined,
          chunks: chunks as UIMessageChunk[],
        };
      }
    );
  });
}

function createChunkStream(
  chunks: UIMessageChunk[]
): ReadableStream<UIMessageChunk> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(structuredClone(chunk));
      }
      controller.close();
    },
  });
}

async function generateFixture({
  extractedCase,
  source,
  upstreamTag,
}: {
  extractedCase: ExtractedCase;
  source: Fixture["source"];
  upstreamTag: string;
}): Promise<Fixture> {
  const writes: JsonValue[] = [];
  let streamError: UIMessageStreamError | undefined;
  const message =
    extractedCase.lastMessage ??
    ({
      id: extractedCase.messageId,
      role: "user",
      parts: [],
    } satisfies UIMessage);

  const stream = readUIMessageStream({
    message: structuredClone(message),
    stream: createChunkStream(extractedCase.chunks),
    onError(error) {
      if (error instanceof UIMessageStreamError) {
        streamError = error;
      }
    },
  });
  for await (const messageSnapshot of stream) {
    const jsonSnapshot = JSON.parse(JSON.stringify(messageSnapshot)) as unknown;
    if (!isJsonValue(jsonSnapshot)) {
      throw new Error(`${extractedCase.name}: generated a non-JSON message`);
    }
    writes.push(jsonSnapshot);
  }

  const fixture: Fixture = {
    upstreamTag,
    source,
    name: extractedCase.name,
    input: {
      messageId: extractedCase.messageId,
      lastMessage: extractedCase.lastMessage
        ? structuredClone(extractedCase.lastMessage)
        : null,
      chunks: extractedCase.chunks.map((chunk) => {
        const jsonChunk = JSON.parse(JSON.stringify(chunk)) as unknown;
        if (!isJsonValue(jsonChunk)) {
          throw new Error(`${extractedCase.name}: chunk is not JSON`);
        }
        return jsonChunk;
      }),
    },
    writes,
  };
  if (streamError != null) {
    fixture.throws = {
      type: "UIMessageStreamError",
      chunkType: streamError.chunkType,
      chunkId: streamError.chunkId,
    };
  }
  return fixture;
}

async function getSourceFile({
  filePath,
}: {
  filePath: string;
}): Promise<ts.SourceFile> {
  const api = new API({ cwd: APP_DIRECTORY });
  try {
    const snapshot = api.updateSnapshot({ openFiles: [filePath] });
    const project = snapshot.getDefaultProjectForFile(filePath);
    const sourceFile = project?.program.getSourceFile(filePath);
    if (sourceFile == null) {
      throw new Error(`TypeScript could not parse ${filePath}`);
    }
    return sourceFile;
  } finally {
    api.close();
  }
}

async function main(): Promise<void> {
  const aiPackage = JSON.parse(
    await readFile(join(APP_DIRECTORY, "node_modules", "ai", "package.json"), {
      encoding: "utf8",
    })
  ) as { version?: unknown };
  if (typeof aiPackage.version !== "string") {
    throw new Error("Could not resolve the installed ai package version");
  }
  const upstreamTag = `ai@${aiPackage.version}`;
  const upstreamUrl =
    `https://raw.githubusercontent.com/vercel/ai/` +
    `${encodeURIComponent(upstreamTag)}/packages/ai/src/ui/` +
    `process-ui-message-stream.test.ts`;
  const response = await fetch(upstreamUrl);
  if (!response.ok) {
    throw new Error(
      `Failed to fetch ${upstreamUrl}: ${response.status} ${response.statusText}`
    );
  }
  const upstreamSource = await response.text();
  await writeFile(UPSTREAM_SOURCE_PATH, upstreamSource, { encoding: "utf8" });

  const sourceFile = await getSourceFile({ filePath: UPSTREAM_SOURCE_PATH });
  const upstreamCases = extractCases({ sourceFile });
  const fixtures = await Promise.all([
    ...upstreamCases.map((extractedCase) =>
      generateFixture({
        extractedCase,
        source: "upstream",
        upstreamTag,
      })
    ),
    ...PHOENIX_CASES.map((extractedCase) =>
      generateFixture({
        extractedCase,
        source: "phoenix",
        upstreamTag,
      })
    ),
  ]);
  await writeFile(FIXTURES_PATH, `${JSON.stringify(fixtures, null, 2)}\n`, {
    encoding: "utf8",
  });
  process.stdout.write(
    `Generated ${upstreamCases.length} upstream and ${PHOENIX_CASES.length} ` +
      `Phoenix fixtures for ${upstreamTag}\n`
  );
}

void main();
