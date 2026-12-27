# Interpreter (Python SDK reference)

## Contents

- [InterpreterService](#interpreterservice)
- [AsyncInterpreterService](#asyncinterpreterservice)
- [InterpreterContext](#interpretercontext)
- [AsyncInterpreterContext](#asyncinterpretercontext)
- [InterpreterContextJSON](#interpretercontextjson)
- [InterpreterProcess](#interpreterprocess)
- [InterpreterLogs](#interpreterlogs)
- [InterpreterError](#interpretererror)
- [InterpreterOutput](#interpreteroutput)
- [InterpreterResult](#interpreterresult)

## InterpreterService

```python
class InterpreterService()
```

Sandbox interpreter namespace: run code in language kernels.

#### InterpreterService.\_\_init\_\_

```python
def __init__() -> None
```

#### InterpreterService.connect\_context

```python
def connect_context(context: str | InterpreterContext | InterpreterContextJSON,
                    /,
                    *,
                    language: str | None = None) -> InterpreterContext
```

Reconnect a context by id (with `language`), handle or `to_json()`, without a request.

With a handle or `to_json()` identity, `language` is optional; one
that differs from the context's language raises
`daytona.v2.errors.BadRequestError`.

#### InterpreterService.create\_context

```python
def create_context(*,
                   language: str,
                   context_id: Optional[str] = None,
                   cwd: Optional[str] = None,
                   env: Optional[Mapping[str, str]] = None) -> InterpreterContext
```

Create an interpreter context: kernel state of its own.

`language` is `"python"`, `"typescript"` or `"javascript"`
(case-sensitive); any other value raises
`daytona.v2.errors.UnsupportedOperationError` (400) before a
kernel is provisioned, while
`daytona.v2.errors.KernelUnavailableError` (503) means a
supported language's kernel failed to install or start (see
`run` for what the first use of a language installs). `cwd`
and `env` apply to every run in the context and are fixed for its
life: a run cannot change them. Code run in the context can read
`env`; pass credentials for HTTPS APIs as project secrets attached to
the sandbox instead.

#### InterpreterService.delete\_context

```python
def delete_context(context: InterpreterContext | InterpreterContextJSON | str,
                   /) -> None
```

#### InterpreterService.list\_contexts

```python
def list_contexts() -> list[InterpreterContext]
```

#### InterpreterService.run

```python
def run(code: str,
        /,
        *,
        language: Optional[str] = None,
        context: str | InterpreterContext | InterpreterContextJSON | None = None,
        isolated: bool = False,
        timeout: Optional[float] = None,
        cwd: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None) -> InterpreterResult
```

Execute code and return the parsed interpreter result.

Without `context` (or `isolated`) runs share kernel state per
`language` (default `"python"`). `context` selects an interpreter
context by handle, `to_json()` identity or id; an id needs
`language`. `isolated=True` runs in a throwaway context. `env`
applies to context-free and isolated runs; a context takes its
environment when it is created. The language's shared context keeps
the environment of the run that started it: a later context-free run
with a different non-empty `env` raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. The code can read `env`; pass credentials for
HTTPS APIs as project secrets attached to the sandbox instead.

A context's working directory is fixed when it is created, like its
environment: `cwd` sets it for an isolated run's throwaway context,
and for a context-free run only when that run starts the language's
shared context (the language's first context-free run). Against a context that
already exists, `cwd` must be omitted or name that context's
directory: a different one raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. For another directory, create a context with
`create_context(cwd=...)`.

For a context-free or isolated run, an
unsupported `language` raises
`daytona.v2.errors.UnsupportedOperationError`, as in
`create_context`. With a context handle or `to_json()`
identity, a `language` that differs from the context's language
raises `daytona.v2.errors.BadRequestError` before any request;
a bare context id takes `language` as the context's language. A
`code` that is not a string, or an empty `language`, raises
`daytona.v2.errors.BadRequestError` before any request.

A rehydrated `kind='code'` process handle can still replay logs and
wait/kill, but it does not reconstruct this decomposed result on
another worker. A vanished explicit context surfaces the API's typed
`SESSION_NOT_FOUND` error
(`daytona.v2.errors.SessionNotFoundError`, 404), and one whose
kernel exited raises `SESSION_ENDED`
(`daytona.v2.errors.SessionEndedError`, 410) until it is
deleted and created again; callers decide whether to recreate the
context and what to rerun. Once the run has ended, a log that does
not end after 4,096 pages or 256 MiB of frame data raises
`daytona.v2.errors.PayloadTooLargeError` rather than return
part of it; a result that timed out reads at most eight log pages
instead.

**Timeout.** `timeout` is the caller wait budget in seconds; `0`
waits unbounded. It is enforced client-side and covers the whole run:

- Time queued in the SDK behind another run of this client in the same
  context counts. A run whose budget runs out while queued in the SDK
  returns a result with `process.reason == "timed_out"` without
  being submitted, and nothing is interrupted.
- The setup requests (creating an `isolated=True` run's throwaway
  context, then submitting the code) are bounded by the budget left.
  One that outlives it raises
  `daytona.v2.errors.ClientTimeoutError` (408,
  `REQUEST_TIMEOUT`), and an isolated run whose context creation
  used up the budget raises
  `daytona.v2.errors.RequestTimeoutError` (408,
  `REQUEST_TIMEOUT`) without running the code. The throwaway context
  is deleted (best effort) either way.
- When the budget runs out during the run, the SDK interrupts the
  kernel (like ^C) and waits up to about 15 more seconds for the run
  to stop before returning the interrupted result, so a run can take
  up to about 15 seconds longer than `timeout` (up to about 25 when
  an older sandbox cannot take the interrupt at once and the SDK keeps
  retrying it). A run already submitted to the sandbox that has not
  reached its kernel yet (the kernel is still starting, or the run
  waits in the sandbox behind a run from another client) ends at once
  with `process.reason == "signaled"` and does not run. A TypeScript or
  JavaScript kernel that has not stopped the run 10 seconds after the
  interrupt is killed by the sandbox: the run normally ends
  `signaled` (it can still return `timed_out` when the sandbox is
  slow to clean up the killed kernel), the kernel's state is lost, and
  its context follows the rule for a kernel that stopped (below).

**First run of a language.** The sandbox starts the language's kernel
on its first run. In a Linux sandbox, GPU sandboxes included, that
takes about two seconds and needs no network access: the platform
provides `ipykernel` and Deno. Python code needs Python in the
image. The platform's Deno needs glibc, so TypeScript and JavaScript
on a musl-based image (such as Alpine) need a `deno` built for it on
the image's `PATH`. A Python the platform's `ipykernel` does not
cover installs `ipykernel` from PyPI (`pypi.org`,
`files.pythonhosted.org`) on its first run, which a network policy
must allow: any Python other than CPython 3.9 to 3.14 on glibc or
3.11 to 3.13 on musl, a free-threaded build, and a Python on an image
with glibc older than 2.26. A macOS sandbox still installs the kernel, which takes a
few seconds longer: Python installs `ipykernel` from PyPI unless the
image's Python already has it and its `venv` module, and TypeScript
and JavaScript download Deno from `dl.deno.land` unless `deno` is
on the image's `PATH`; under a network policy that blocks those
hosts, allow those domains, or use an image whose Python has
`ipykernel` and `venv` and that has `deno` on its `PATH`. When
the sandbox ends the run before the code reaches a kernel (most often a
kernel that could not be installed or started), this raises
`daytona.v2.errors.KernelUnavailableError` (503, source
`SDK`) carrying the sandbox's setup diagnostic. A run that waited
behind another run in an explicit context that ended meanwhile (its
kernel exited, or the context was deleted) raises
`daytona.v2.errors.SessionEndedError` (410, source `SDK`)
carrying the sandbox's diagnostic instead. A kernel that stops
during the run returns the output produced so far with
`process.reason == "lost"`; its state is gone. Context-free runs
start a new kernel on the next run; an explicit context has ended, and
every later run in it raises `SESSION_ENDED` until it is deleted and
created again.

## AsyncInterpreterService

```python
class AsyncInterpreterService()
```

Sandbox interpreter namespace: run code in language kernels.

#### AsyncInterpreterService.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncInterpreterService.create\_context

```python
async def create_context(*,
                         language: str,
                         context_id: Optional[str] = None,
                         cwd: Optional[str] = None,
                         env: Optional[Mapping[str, str]] = None) -> AsyncInterpreterContext
```

Create an interpreter context: kernel state of its own.

`language` is `"python"`, `"typescript"` or `"javascript"`
(case-sensitive); any other value raises
`daytona.v2.errors.UnsupportedOperationError` (400) before a
kernel is provisioned, while
`daytona.v2.errors.KernelUnavailableError` (503) means a
supported language's kernel failed to install or start (see
`run` for what the first use of a language installs). `cwd`
and `env` apply to every run in the context and are fixed for its
life: a run cannot change them. Code run in the context can read
`env`; pass credentials for HTTPS APIs as project secrets attached to
the sandbox instead.

#### AsyncInterpreterService.connect\_context

```python
def connect_context(context: str | AsyncInterpreterContext | InterpreterContextJSON,
                    /,
                    *,
                    language: str | None = None) -> AsyncInterpreterContext
```

Reconnect a context by id (with `language`), handle or `to_json()`, without a request.

With a handle or `to_json()` identity, `language` is optional; one
that differs from the context's language raises
`daytona.v2.errors.BadRequestError`.

#### AsyncInterpreterService.list\_contexts

```python
async def list_contexts() -> list[AsyncInterpreterContext]
```

#### AsyncInterpreterService.delete\_context

```python
async def delete_context(context: AsyncInterpreterContext | InterpreterContextJSON | str,
                         /) -> None
```

#### AsyncInterpreterService.run

```python
async def run(code: str,
              /,
              *,
              language: Optional[str] = None,
              context: str | AsyncInterpreterContext | InterpreterContextJSON | None = None,
              isolated: bool = False,
              timeout: Optional[float] = None,
              cwd: Optional[str] = None,
              env: Optional[Mapping[str, str]] = None) -> InterpreterResult
```

Execute code and return the parsed interpreter result.

Without `context` (or `isolated`) runs share kernel state per
`language` (default `"python"`). `context` selects an interpreter
context by handle, `to_json()` identity or id; an id needs
`language`. `isolated=True` runs in a throwaway context. `env`
applies to context-free and isolated runs; a context takes its
environment when it is created. The language's shared context keeps
the environment of the run that started it: a later context-free run
with a different non-empty `env` raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. The code can read `env`; pass credentials for
HTTPS APIs as project secrets attached to the sandbox instead.

A context's working directory is fixed when it is created, like its
environment: `cwd` sets it for an isolated run's throwaway context,
and for a context-free run only when that run starts the language's
shared context (the language's first context-free run). Against a context that
already exists, `cwd` must be omitted or name that context's
directory: a different one raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. For another directory, create a context with
`create_context(cwd=...)`.

For a context-free or isolated run, an
unsupported `language` raises
`daytona.v2.errors.UnsupportedOperationError`, as in
`create_context`. With a context handle or `to_json()`
identity, a `language` that differs from the context's language
raises `daytona.v2.errors.BadRequestError` before any request;
a bare context id takes `language` as the context's language. A
`code` that is not a string, or an empty `language`, raises
`daytona.v2.errors.BadRequestError` before any request.

A rehydrated `kind='code'` process handle can still replay logs and
wait/kill, but it does not reconstruct this decomposed result on
another worker. A vanished explicit context surfaces the API's typed
`SESSION_NOT_FOUND` error
(`daytona.v2.errors.SessionNotFoundError`, 404), and one whose
kernel exited raises `SESSION_ENDED`
(`daytona.v2.errors.SessionEndedError`, 410) until it is
deleted and created again; callers decide whether to recreate the
context and what to rerun. Once the run has ended, a log that does
not end after 4,096 pages or 256 MiB of frame data raises
`daytona.v2.errors.PayloadTooLargeError` rather than return
part of it; a result that timed out reads at most eight log pages
instead.

**Timeout.** `timeout` is the caller wait budget in seconds; `0`
waits unbounded. It is enforced client-side and covers the whole run:

- Time queued in the SDK behind another run of this client in the same
  context counts. A run whose budget runs out while queued in the SDK
  returns a result with `process.reason == "timed_out"` without
  being submitted, and nothing is interrupted.
- The setup requests (creating an `isolated=True` run's throwaway
  context, then submitting the code) are bounded by the budget left.
  One that outlives it raises
  `daytona.v2.errors.ClientTimeoutError` (408,
  `REQUEST_TIMEOUT`), and an isolated run whose context creation
  used up the budget raises
  `daytona.v2.errors.RequestTimeoutError` (408,
  `REQUEST_TIMEOUT`) without running the code. The throwaway context
  is deleted (best effort) either way.
- When the budget runs out during the run, the SDK interrupts the
  kernel (like ^C) and waits up to about 15 more seconds for the run
  to stop before returning the interrupted result, so a run can take
  up to about 15 seconds longer than `timeout` (up to about 25 when
  an older sandbox cannot take the interrupt at once and the SDK keeps
  retrying it). A run already submitted to the sandbox that has not
  reached its kernel yet (the kernel is still starting, or the run
  waits in the sandbox behind a run from another client) ends at once
  with `process.reason == "signaled"` and does not run. A TypeScript or
  JavaScript kernel that has not stopped the run 10 seconds after the
  interrupt is killed by the sandbox: the run normally ends
  `signaled` (it can still return `timed_out` when the sandbox is
  slow to clean up the killed kernel), the kernel's state is lost, and
  its context follows the rule for a kernel that stopped (below).

**First run of a language.** The sandbox starts the language's kernel
on its first run. In a Linux sandbox, GPU sandboxes included, that
takes about two seconds and needs no network access: the platform
provides `ipykernel` and Deno. Python code needs Python in the
image. The platform's Deno needs glibc, so TypeScript and JavaScript
on a musl-based image (such as Alpine) need a `deno` built for it on
the image's `PATH`. A Python the platform's `ipykernel` does not
cover installs `ipykernel` from PyPI (`pypi.org`,
`files.pythonhosted.org`) on its first run, which a network policy
must allow: any Python other than CPython 3.9 to 3.14 on glibc or
3.11 to 3.13 on musl, a free-threaded build, and a Python on an image
with glibc older than 2.26. A macOS sandbox still installs the kernel, which takes a
few seconds longer: Python installs `ipykernel` from PyPI unless the
image's Python already has it and its `venv` module, and TypeScript
and JavaScript download Deno from `dl.deno.land` unless `deno` is
on the image's `PATH`; under a network policy that blocks those
hosts, allow those domains, or use an image whose Python has
`ipykernel` and `venv` and that has `deno` on its `PATH`. When
the sandbox ends the run before the code reaches a kernel (most often a
kernel that could not be installed or started), this raises
`daytona.v2.errors.KernelUnavailableError` (503, source
`SDK`) carrying the sandbox's setup diagnostic. A run that waited
behind another run in an explicit context that ended meanwhile (its
kernel exited, or the context was deleted) raises
`daytona.v2.errors.SessionEndedError` (410, source `SDK`)
carrying the sandbox's diagnostic instead. A kernel that stops
during the run returns the output produced so far with
`process.reason == "lost"`; its state is gone. Context-free runs
start a new kernel on the next run; an explicit context has ended, and
every later run in it raises `SESSION_ENDED` until it is deleted and
created again.

## InterpreterContext

```python
class InterpreterContext()
```

An interpreter context: kernel state of its own in one sandbox.

Built by the interpreter service (`create_context()`,
`connect_context()`, `list_contexts()`), never directly. Serialize it
with `to_json` and reconnect with `interpreter.connect_context()`.

#### InterpreterContext.\_\_init\_\_

```python
def __init__() -> None
```

#### InterpreterContext.sandbox\_id

```python
@property
def sandbox_id() -> str
```

#### InterpreterContext.context\_id

```python
@property
def context_id() -> str
```

#### InterpreterContext.language

```python
@property
def language() -> str
```

#### InterpreterContext.close

```python
def close() -> None
```

Delete this context and its kernel state.

#### InterpreterContext.run

```python
def run(code: str,
        /,
        *,
        cwd: Optional[str] = None,
        timeout: Optional[float] = None) -> InterpreterResult
```

Execute code inside this interpreter context.

The working directory and environment variables are set when the
context is created. `cwd` cannot change the directory: omit it, or
pass the context's own directory; a different one raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. If the context vanished, the API's typed
`SESSION_NOT_FOUND` error surfaces unchanged, and once its kernel
exited (the run that was executing ends with
`process.reason == "lost"`) every later run raises
`daytona.v2.errors.SessionEndedError` (`SESSION_ENDED`,
410) until the context is deleted and created again, so the caller can
recreate the context and decide what code, if any, is safe to rerun. A
run the sandbox ended before the code reached a kernel raises
`daytona.v2.errors.KernelUnavailableError`, or
`daytona.v2.errors.SessionEndedError` when the context ended
while the run waited, as `InterpreterService.run`
describes. `timeout` is the caller wait budget in seconds; `0`
waits unbounded. A run whose budget runs out while queued behind
another run in this context returns a result with
`process.reason == "timed_out"` without starting; a code submission
that outlives the budget left raises
`daytona.v2.errors.ClientTimeoutError` (408,
`REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
interrupted, and the SDK waits up to about 15 more seconds (up to
about 25 when the interrupt has to be retried) for it to stop, as
`InterpreterService.run` describes.

#### InterpreterContext.to\_json

```python
def to_json() -> InterpreterContextJSON
```

Return the context's JSON-safe identity for `interpreter.connect_context()`.

## AsyncInterpreterContext

```python
class AsyncInterpreterContext()
```

An interpreter context: kernel state of its own in one sandbox.

Built by the interpreter service (`create_context()`,
`connect_context()`, `list_contexts()`), never directly. Serialize it
with `to_json` and reconnect with `interpreter.connect_context()`.

#### AsyncInterpreterContext.\_\_init\_\_

```python
def __init__() -> None
```

#### AsyncInterpreterContext.to\_json

```python
def to_json() -> InterpreterContextJSON
```

Return the context's JSON-safe identity for `interpreter.connect_context()`.

#### AsyncInterpreterContext.run

```python
async def run(code: str,
              /,
              *,
              cwd: Optional[str] = None,
              timeout: Optional[float] = None) -> InterpreterResult
```

Execute code inside this interpreter context.

The working directory and environment variables are set when the
context is created. `cwd` cannot change the directory: omit it, or
pass the context's own directory; a different one raises
`daytona.v2.errors.UnsupportedOperationError` (400) and the
code does not run. If the context vanished, the API's typed
`SESSION_NOT_FOUND` error surfaces unchanged, and once its kernel
exited (the run that was executing ends with
`process.reason == "lost"`) every later run raises
`daytona.v2.errors.SessionEndedError` (`SESSION_ENDED`,
410) until the context is deleted and created again, so the caller can
recreate the context and decide what code, if any, is safe to rerun. A
run the sandbox ended before the code reached a kernel raises
`daytona.v2.errors.KernelUnavailableError`, or
`daytona.v2.errors.SessionEndedError` when the context ended
while the run waited, as `AsyncInterpreterService.run`
describes. `timeout` is the caller wait budget in seconds; `0`
waits unbounded. A run whose budget runs out while queued behind
another run in this context returns a result with
`process.reason == "timed_out"` without starting; a code submission
that outlives the budget left raises
`daytona.v2.errors.ClientTimeoutError` (408,
`REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
interrupted, and the SDK waits up to about 15 more seconds (up to
about 25 when the interrupt has to be retried) for it to stop, as
`AsyncInterpreterService.run` describes.

#### AsyncInterpreterContext.close

```python
async def close() -> None
```

Delete this context and its kernel state.

## InterpreterContextJSON

```python
class InterpreterContextJSON(TypedDict)
```

An interpreter context's serialized identity (`context.to_json()`).

The same camelCase shape the TypeScript SDK produces and reads.

**Attributes**:

- `sandboxId` _str_
- `contextId` _str_
- `language` _str_

## InterpreterProcess

```python
@dataclass(frozen=True, kw_only=True)
class InterpreterProcess(WaitResult)
```

**Attributes**:

- `process_id` _Optional\[str\] = None_ - The code execution's process; `None` when the run timed out while
  queued behind earlier runs of its context and was never submitted.

## InterpreterLogs

```python
@dataclass(frozen=True, kw_only=True)
class InterpreterLogs()
```

**Attributes**:

- `stdout` _str = ''_
- `stderr` _str = ''_

## InterpreterError

```python
@dataclass(frozen=True, kw_only=True)
class InterpreterError()
```

**Attributes**:

- `name` _str_
- `value` _str_
- `traceback` _tuple\[str, ...\] = ()_

## InterpreterOutput

```python
@dataclass(frozen=True, kw_only=True)
class InterpreterOutput()
```

**Attributes**:

- `data` _JsonObject_
- `is_main_result` _bool_
- `text` _Optional\[str\] = None_
- `html` _Optional\[str\] = None_
- `png` _Optional\[str\] = None_
- `svg` _Optional\[str\] = None_
- `json` _Optional\[JsonValue\] = None_

## InterpreterResult

```python
@dataclass(frozen=True, kw_only=True)
class InterpreterResult()
```

Interpreter run result.

**Attributes**:

- `process` _InterpreterProcess_
- `results` _tuple\[InterpreterOutput, ...\] = ()_
- `logs` _InterpreterLogs = field(default_factory=InterpreterLogs)_
- `error` _Optional\[InterpreterError\] = None_
