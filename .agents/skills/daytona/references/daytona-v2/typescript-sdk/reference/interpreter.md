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

Execute code inside this interpreter context. The working directory and
environment variables are set when the context is created: `cwd` cannot
change the directory (omit it, or pass the context's own directory; a
different one throws `UnsupportedOperationError` (400) and the code does
not run). If the context vanished, the typed SESSION_NOT_FOUND error
surfaces unchanged, and once its kernel exited (the run that was
executing ends with `process.reason === 'lost'`) every later run throws
`SessionEndedError` (SESSION_ENDED, 410) until the context is deleted and
created again, so the caller can recreate the context and decide what
code, if any, is safe to rerun. A run the sandbox ended before the code
reached a kernel throws `KernelUnavailableError`, or `SessionEndedError`
when the context ended while the run waited, as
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
apply to every run in it and are fixed for its life: a run cannot change
them. See `run` for what the first use of a language installs.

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
error (`SessionNotFoundError`, 404), and one whose kernel exited throws
SESSION_ENDED (`SessionEndedError`, 410) until it is deleted and created
again; callers decide whether to recreate the context and what to rerun.

A context's working directory is fixed when it is created, like its
environment: `cwd` sets it for an isolated run's throwaway context, and
for a context-free run only when that run starts the language's shared
context (the language's first context-free run). Against a context that already
exists, `cwd` must be omitted or name that context's directory: a
different one throws `UnsupportedOperationError` (400) and the code does
not run. For another directory, create a context with
`createContext({ cwd })`.

**First run of a language.** The sandbox starts the language's kernel on
its first run. In a Linux sandbox, GPU sandboxes included, that takes
about two seconds and needs no network access: the platform provides
`ipykernel` and Deno. Python code needs Python in the image. The
platform's Deno needs glibc, so TypeScript and JavaScript on a musl-based
image (such as Alpine) need a `deno` built for it on the image's `PATH`.
A Python the platform's `ipykernel` does not cover installs `ipykernel`
from PyPI (`pypi.org`, `files.pythonhosted.org`) on its first run, which
a network policy must allow: any Python other than CPython 3.9 to 3.14 on
glibc or 3.11 to 3.13 on musl, a free-threaded build, and a Python on an
image with glibc older than 2.26. A macOS sandbox still
installs the kernel, which takes a few seconds longer: Python installs
`ipykernel` from PyPI unless the image's Python already has it and its
`venv` module, and TypeScript and JavaScript download Deno from
`dl.deno.land` unless `deno` is on the image's `PATH`; under a network
policy that blocks those hosts, allow those domains, or use an image
whose Python has `ipykernel` and `venv` and that has `deno` on its
`PATH`. When the sandbox ends the run before the code reaches a kernel
(most often a kernel that could not be installed or started), this throws `KernelUnavailableError` (503,
source `SDK`) carrying the sandbox's setup diagnostic. A run that waited
behind another run in an explicit context that ended meanwhile (its
kernel exited, or the context was deleted) throws `SessionEndedError`
(410, source `SDK`) carrying the sandbox's diagnostic instead. A kernel
that stops during the run returns the output produced so far with
`process.reason === 'lost'`; its state is gone. Context-free runs start
a new kernel on the next run; an explicit context has ended, and every
later run in it throws SESSION_ENDED until it is deleted and created
again.

A `code` that is not a string, or an empty `language`, throws
`BadRequestError` before any request. Once the run has ended, a log that
does not end after 4,096 pages or 256 MiB of frame data throws
`PayloadTooLargeError` rather than return part of it; a result that
timed out reads at most eight log pages instead.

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
- `cwd?` _string_ - The working directory of the context the run creates: an `isolated`
  run's throwaway context, or the language's shared context when this
  context-free run starts it (the language's first context-free run). A context's
  directory is fixed when it is created: against one that already exists,
  omit `cwd` or pass that context's directory; a different one throws
  `UnsupportedOperationError` (400) and the code does not run. For another
  directory, use `createContext({ cwd })`.
- `env?` _Readonly\<Record\<string, string\>\>_ - Environment of a context-free or isolated run; a context takes its
  environment when it is created. The language's shared context keeps the
  environment of the run that started it: a later context-free run with a
  different non-empty `env` throws `UnsupportedOperationError` (400) and
  the code does not run. The code can read these variables: pass
  credentials for HTTPS APIs as project secrets attached to the sandbox
  instead.
- `timeoutSeconds?` _number_ - Caller wait budget in seconds; omitted or `0` waits unbounded. It is
  enforced client-side and covers the whole run:

  - Time queued in the SDK behind another run of this client in the same
  context counts. A run whose budget runs out while queued in the SDK
  returns a result with `process.reason` `'timed_out'` without being
  submitted, and nothing is interrupted.
  - The setup requests (creating an `isolated` run's throwaway context, then
  submitting the code) are bounded by the budget left. One that outlives
  it throws `ClientTimeoutError` (408, `REQUEST_TIMEOUT`), and an isolated
  run whose context creation used up the budget throws
  `RequestTimeoutError` (408, `REQUEST_TIMEOUT`) without running the code.
  The throwaway context is deleted (best effort) either way.
  - When the budget runs out during the run, the SDK interrupts the kernel
  (like ^C) and waits up to about 15 more seconds for the run to stop
  before returning the interrupted result, so a run can take up to about
  15 seconds longer than `timeoutSeconds` (up to about 25 when an older
  sandbox cannot take the interrupt at once and the SDK keeps retrying
  it). A run already submitted to the sandbox that has not reached its
  kernel yet (the kernel is still starting, or the run waits in the
  sandbox behind a run from another client) ends at once with
  `process.reason` `'signaled'` and does not run. A TypeScript or JavaScript kernel that
  has not stopped the run 10 seconds after the interrupt is killed by the
  sandbox: the run normally ends `'signaled'` (it can still return
  `'timed_out'` when the sandbox is slow to clean up the killed kernel),
  the kernel's state is lost, and its context follows the rule for a
  kernel that stopped (see `interpreter.run()`).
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

Options of `context.run()`: the context fixes the language, working directory and environment.

**Properties**:

- `cwd?` _string_ - The context's working directory is fixed when it is created: omit `cwd`
  or pass that directory. A different one throws
  `UnsupportedOperationError` (400) and the code does not run.
- `timeoutSeconds?` _number_ - Caller wait budget in seconds; omitted or `0` waits unbounded. A run
  whose budget runs out while queued behind another run in this context
  returns a result with `process.reason` `'timed_out'` without starting; a
  code submission that outlives the budget left throws `ClientTimeoutError`
  (408, `REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
  interrupted, and the SDK waits up to about 15 more seconds (up to about
  25 when the interrupt has to be retried) for it to stop, as for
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
- `cwd?` _string_ - The context's working directory, fixed for its life.
- `env?` _Readonly\<Record\<string, string\>\>_ - The context's environment, fixed for its life. Code run in the context can read it: pass credentials for HTTPS APIs as project secrets attached to the sandbox instead.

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
