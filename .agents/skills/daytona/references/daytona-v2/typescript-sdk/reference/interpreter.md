# Interpreter (TypeScript SDK reference)

## Contents

- [InterpreterContext](#interpretercontext)
- [InterpreterService](#interpreterservice)
- [InterpreterError](#interpretererror)
- [InterpreterLogs](#interpreterlogs)
- [InterpreterOutput](#interpreteroutput)
- [InterpreterProcess](#interpreterprocess)
- [InterpreterRunOptions](#interpreterrunoptions)
- [InterpreterContextRunOptions](#interpretercontextrunoptions)
- [InterpreterContextJSON](#interpretercontextjson)
- [InterpreterContextOptions](#interpretercontextoptions)
- [InterpreterContextReference](#interpretercontextreference)
- [InterpreterResult](#interpreterresult)

## InterpreterContext

An interpreter context: kernel state of its own in one sandbox. Built by
the interpreter service (`createContext()`, `connectContext()`,
`listContexts()`), never directly. Serialize it with `toJSON()` and
reconnect with `interpreter.connectContext()`.

**Properties**:

- `contextId` _string_
- `language` _string_
- `sandboxId` _string_
- `#transport` _HttpTransport_
- `#executionQueue` _ContextExecutionQueue_
- `#onClose` _() =\> Promise\<void\>_

### Constructors

#### Constructor

```ts
new InterpreterContext(token: Internal, ...init: never[]): InterpreterContext;
```

Built by the SDK: get it from `sandbox.interpreter.createContext()` or `connectContext()`.

**Parameters**:

- `token` _Internal_
- `...init: never[]`

**Returns**:

- `InterpreterContext`

### Methods

#### \[Symbol.asyncDispose\]()

```ts
[Symbol.asyncDispose](): Promise<void>;
```

Deletes the context on `await using` scope exit, exactly as `close()` does.

**Returns**:

- `Promise<void>`

#### #runMs()

```ts
#runMs(
   code: string,
   cwd: string | undefined,
   timeoutMs: number | undefined,
   signal: AbortSignal | undefined): Promise<InterpreterResult>;
```

Run with a caller budget in milliseconds (`0` = unbounded).

**Parameters**:

- `code` _string_
- `cwd` _string \| undefined_
- `timeoutMs` _number \| undefined_
- `signal` _AbortSignal \| undefined_

**Returns**:

- `Promise<InterpreterResult>`

#### close()

```ts
close(): Promise<void>;
```

Delete this context and its kernel state.

**Returns**:

- `Promise<void>`

#### run()

```ts
run(
   code: string,
   options: InterpreterContextRunOptions = {}): Promise<InterpreterResult>;
```

Execute code inside this interpreter context. Environment variables are
set when the context is created. If the context vanished, the typed
SESSION_NOT_FOUND error surfaces unchanged so the caller can recreate the
context and decide what code, if any, is safe to rerun. A run the
sandbox ended before the code reached a kernel throws
`KernelUnavailableError`, as
`InterpreterService.run` describes.

**Parameters**:

- `code` _string_
- `options` _InterpreterContextRunOptions = \{\}_

**Returns**:

- `Promise<InterpreterResult>`

#### toJSON()

```ts
toJSON(): InterpreterContextJSON;
```

The context's JSON-safe identity, for `interpreter.connectContext()`.

**Returns**:

- `InterpreterContextJSON`

#### toString()

```ts
toString(): string;
```

The context's identity, `InterpreterContext(sandboxId='…', contextId='…', language='…')`;
`util.inspect()` shows the same.

**Returns**:

- `string`

***

## InterpreterService

Sandbox interpreter namespace (`sandbox.interpreter`): run code in language kernels.

### Constructors

#### Constructor

```ts
new InterpreterService(token: Internal, ...init: never[]): InterpreterService;
```

Built by the SDK: get it from `sandbox.interpreter`.

**Parameters**:

- `token` _Internal_
- `...init: never[]`

**Returns**:

- `InterpreterService`

### Methods

#### connectContext()

```ts
connectContext(
   context: string | InterpreterContextReference | InterpreterContextJSON,
   language?: string): InterpreterContext;
```

Reconnect a context by id (with `language`), handle or `toJSON()` identity, without a request.
With a handle or identity, `language` is optional; one that differs from
the context's language throws `BadRequestError`.

**Parameters**:

- `context` _string \| InterpreterContextReference \| InterpreterContextJSON_
- `language?` _string_

**Returns**:

- `InterpreterContext`

#### createContext()

```ts
createContext(options: InterpreterContextOptions): Promise<InterpreterContext>;
```

Create an interpreter context: kernel state of its own. `cwd` and `env`
apply to every run in it. See `run` for what the first use of a
language installs.

**Parameters**:

- `options` _InterpreterContextOptions_

**Returns**:

- `Promise<InterpreterContext>`

#### deleteContext()

```ts
deleteContext(
   context: string | InterpreterContextReference | InterpreterContextJSON): Promise<void>;
```

**Parameters**:

- `context` _string \| InterpreterContextReference \| InterpreterContextJSON_

**Returns**:

- `Promise<void>`

#### listContexts()

```ts
listContexts(): Promise<InterpreterContext[]>;
```

**Returns**:

- `Promise<InterpreterContext[]>`

#### run()

```ts
run(code: string, options: InterpreterRunOptions = {}): Promise<InterpreterResult>;
```

Execute code and return the parsed interpreter result. Without `context`
(or `isolated`) runs share kernel state per `language` (default
`'python'`); `context` selects an interpreter context by handle,
`toJSON()` identity or id (an id needs `language`); `isolated: true`
runs in a throwaway context.
Rehydrated `kind:'code'` process handles can replay logs and wait/kill,
but they do not recreate this decomposed result on another worker.
A vanished explicit context surfaces the typed SESSION_NOT_FOUND
error; callers decide whether to recreate the context and what to rerun.

**First run of a language.** The sandbox starts the language's kernel on
its first run, installing it when the image does not ship it: Python
installs `ipykernel` from PyPI (`pypi.org`, `files.pythonhosted.org`)
unless the image's Python already has it and its `venv` module;
TypeScript and JavaScript
download Deno from `dl.deno.land` unless `deno` is on the image's `PATH`.
That run takes a few seconds longer, and under a network policy that
blocks those hosts it cannot install the kernel: allow those domains, or
use an image that ships `ipykernel` / `deno`. When the sandbox ends the
run before the code reaches a kernel (most often a kernel that could not
be installed or started), this throws `KernelUnavailableError` (503,
source `SDK`) carrying the sandbox's setup diagnostic. The sandbox
reports no error code for such a run: a context that is already gone
when the run is submitted throws SESSION_NOT_FOUND as above, but one
deleted while the run waits behind another run in it ends the run this
way and throws this error. A kernel that stops during the run returns
the output produced so far with `process.reason === 'lost'`; its state
is gone and the next run starts a new kernel.

A `code` that is not a string, or an empty `language`, throws
`BadRequestError` before any request.

**Parameters**:

- `code` _string_
- `options` _InterpreterRunOptions = \{\}_

**Returns**:

- `Promise<InterpreterResult>`

***

## InterpreterError

**Properties**:

- `name` _string_
- `value` _string_
- `traceback` _readonly string\[\]_

***

## InterpreterLogs

**Properties**:

- `stdout` _string_
- `stderr` _string_

***

## InterpreterOutput

**Properties**:

- `data` _Readonly\<Record\<string, unknown\>\>_
- `isMainResult` _boolean_
- `text?` _string_
- `html?` _string_
- `png?` _string_
- `svg?` _string_
- `json?` _unknown_

***

## InterpreterProcess

**Properties**:

- `reason` _ProcessReason_
- `exitCode?` _number_
- `signal?` _string_
- `rawReason?` _string_
- `processId?` _string_ - The code execution's process; absent when the run timed out while queued
  behind earlier runs of its context and was never submitted.

***

## InterpreterRunOptions

Options of `interpreter.run()` / `sandbox.runCode()`. Without `context` (or
`isolated`) runs share kernel state per `language` (default `'python'`).
`context` selects an interpreter context by handle, `toJSON()` identity or
id; an id needs `language`. `env` applies to context-free and isolated
runs; a context takes its environment when it is created.

**Properties**:

- `language?` _'python' \| 'typescript' \| 'javascript' \| (string & \{\})_ - `'python'`, `'typescript'` or `'javascript'` (case-sensitive). For a
  context-free or isolated run, any other value throws
  `UnsupportedOperationError` (400) before a kernel is provisioned, and
  `KernelUnavailableError` (503) means a supported language's kernel failed
  to install or start. With a context handle or `toJSON()` identity, a
  language that differs from the context's language throws
  `BadRequestError` before any request; a bare context id takes `language`
  as the context's language.
- `context?` _string \| InterpreterContextReference \| InterpreterContextJSON_
- `isolated?` _boolean_
- `cwd?` _string_
- `env?` _Readonly\<Record\<string, string\>\>_
- `timeoutSeconds?` _number_ - Caller wait budget in seconds; omitted or `0` waits unbounded. It is
  enforced client-side and covers the whole run:

  - Time queued behind another run in the same context counts. A run whose
  budget runs out while queued returns a result with `process.reason`
  `'timed_out'` without starting, and nothing is interrupted.
  - The setup requests (creating an `isolated` run's throwaway context, then
  submitting the code) are bounded by the budget left. One that outlives
  it throws `ClientTimeoutError` (408, `REQUEST_TIMEOUT`), and an isolated
  run whose context creation used up the budget throws
  `RequestTimeoutError` (408, `REQUEST_TIMEOUT`) without running the code.
  The throwaway context is deleted (best effort) either way.
  - When the budget runs out during the run, the SDK interrupts the kernel
  (like ^C) and waits up to about 10 more seconds for the run to stop
  before returning the interrupted result, so a run can take up to about
  10 seconds longer than `timeoutSeconds` (up to about 20 when the
  sandbox cannot take the interrupt at once and the SDK keeps retrying
  it).
- `signal?` _AbortSignal_ - Aborting it ends the call: the in-flight request is cancelled and the
  call rejects with the cancellation error (`REQUEST_CANCELLED`, 499, with
  the signal's reason as `cause`). An already aborted signal sends no
  request, and a run waiting behind another in its context leaves the
  queue. The code keeps running in its kernel: an interrupt or a deleted
  context stops it. An isolated run still tries to delete its context (best
  effort) before it rejects, and once `timeoutSeconds` has expired the SDK's interrupt
  request is not cut short by an abort.

***

## InterpreterContextRunOptions

Options of `context.run()`: the context fixes the language and environment.

**Properties**:

- `cwd?` _string_
- `timeoutSeconds?` _number_ - Caller wait budget in seconds; omitted or `0` waits unbounded. A run
  whose budget runs out while queued behind another run in this context
  returns a result with `process.reason` `'timed_out'` without starting; a
  code submission that outlives the budget left throws `ClientTimeoutError`
  (408, `REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
  interrupted, and the SDK waits up to about 10 more seconds (up to about
  20 when the interrupt has to be retried) for it to stop, as for
  `interpreter.run()`.
- `signal?` _AbortSignal_ - Aborting it ends the call: the in-flight request is cancelled, nothing
  more is sent, and the call rejects with the cancellation error
  (`REQUEST_CANCELLED`, 499, with the signal's reason as `cause`). An
  already aborted signal sends no request. The code keeps running in its
  kernel: an interrupt or a deleted context stops it.

***

## InterpreterContextJSON

An interpreter context's serialized identity (`context.toJSON()`), the same shape the Python SDK writes.

**Properties**:

- `sandboxId` _string_
- `contextId` _string_
- `language` _string_

***

## InterpreterContextOptions

**Properties**:

- `language` _'python' \| 'typescript' \| 'javascript' \| (string & \{\})_ - `'python'`, `'typescript'` or `'javascript'` (case-sensitive). Any other
  value throws `UnsupportedOperationError` (400) before a kernel is
  provisioned; `KernelUnavailableError` (503) means a supported language's
  kernel failed to install or start.
- `contextId?` _string_
- `cwd?` _string_
- `env?` _Readonly\<Record\<string, string\>\>_

***

## InterpreterContextReference

Anything that names an interpreter context (an `InterpreterContext` handle is one).

**Properties**:

- `sandboxId` _string_
- `contextId` _string_
- `language` _string_

***

## InterpreterResult

**Properties**:

- `process` _InterpreterProcess_
- `results` _readonly InterpreterOutput\[\]_
- `logs` _InterpreterLogs_
- `error?` _InterpreterError_
