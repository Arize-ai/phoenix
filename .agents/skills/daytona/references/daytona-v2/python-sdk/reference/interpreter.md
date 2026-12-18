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
and `env` apply to every run in the context.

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
environment when it is created. For a context-free or isolated run, an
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
`SESSION_NOT_FOUND` error; callers decide whether to recreate the
context and what to rerun.

**Timeout.** `timeout` is the caller wait budget in seconds; `0`
waits unbounded. It is enforced client-side and covers the whole run:

- Time queued behind another run in the same context counts. A run
  whose budget runs out while queued returns a result with
  `process.reason == "timed_out"` without starting, and nothing is
  interrupted.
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
  kernel (like ^C) and waits up to about 10 more seconds for the run
  to stop before returning the interrupted result, so a run can take
  up to about 10 seconds longer than `timeout` (up to about 20 when
  the sandbox cannot take the interrupt at once and the SDK keeps
  retrying it).

**First run of a language.** The sandbox starts the language's kernel
on its first run, installing it when the image does not ship it:
Python installs `ipykernel` from PyPI (`pypi.org`,
`files.pythonhosted.org`) unless the image's Python already has it
and its `venv` module;
TypeScript and JavaScript download Deno from `dl.deno.land` unless
`deno` is on the image's `PATH`. That run takes a few seconds
longer, and under a network policy that blocks those hosts it cannot
install the kernel: allow those domains, or use an image that ships
`ipykernel` / `deno`. When the sandbox ends the run before the
code reaches a kernel (most often a kernel that could not be installed
or started), this raises
`daytona.v2.errors.KernelUnavailableError` (503, source
`SDK`) carrying the sandbox's setup diagnostic. The sandbox reports
no error code for such a run: a context that is already gone when the
run is submitted raises `SESSION_NOT_FOUND` as above, but one
deleted while the run waits behind another run in it ends the run
this way and raises this error. A kernel that stops
during the run returns the output produced so far with
`process.reason == "lost"`; its state is gone and the next run starts
a new kernel.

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
and `env` apply to every run in the context.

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
environment when it is created. For a context-free or isolated run, an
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
`SESSION_NOT_FOUND` error; callers decide whether to recreate the
context and what to rerun.

**Timeout.** `timeout` is the caller wait budget in seconds; `0`
waits unbounded. It is enforced client-side and covers the whole run:

- Time queued behind another run in the same context counts. A run
  whose budget runs out while queued returns a result with
  `process.reason == "timed_out"` without starting, and nothing is
  interrupted.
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
  kernel (like ^C) and waits up to about 10 more seconds for the run
  to stop before returning the interrupted result, so a run can take
  up to about 10 seconds longer than `timeout` (up to about 20 when
  the sandbox cannot take the interrupt at once and the SDK keeps
  retrying it).

**First run of a language.** The sandbox starts the language's kernel
on its first run, installing it when the image does not ship it:
Python installs `ipykernel` from PyPI (`pypi.org`,
`files.pythonhosted.org`) unless the image's Python already has it
and its `venv` module;
TypeScript and JavaScript download Deno from `dl.deno.land` unless
`deno` is on the image's `PATH`. That run takes a few seconds
longer, and under a network policy that blocks those hosts it cannot
install the kernel: allow those domains, or use an image that ships
`ipykernel` / `deno`. When the sandbox ends the run before the
code reaches a kernel (most often a kernel that could not be installed
or started), this raises
`daytona.v2.errors.KernelUnavailableError` (503, source
`SDK`) carrying the sandbox's setup diagnostic. The sandbox reports
no error code for such a run: a context that is already gone when the
run is submitted raises `SESSION_NOT_FOUND` as above, but one
deleted while the run waits behind another run in it ends the run
this way and raises this error. A kernel that stops
during the run returns the output produced so far with
`process.reason == "lost"`; its state is gone and the next run starts
a new kernel.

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

Environment variables are set when the context is created. If the
context vanished, the API's typed `SESSION_NOT_FOUND` error surfaces
unchanged so the caller can recreate the context and decide what code,
if any, is safe to rerun. A run the sandbox ended before the code
reached a kernel raises
`daytona.v2.errors.KernelUnavailableError`, as
`InterpreterService.run` describes. `timeout` is the
caller wait budget in seconds; `0` waits unbounded. A run whose
budget runs out while queued behind another run in this context
returns a result with `process.reason == "timed_out"` without
starting; a code submission that outlives the budget left raises
`daytona.v2.errors.ClientTimeoutError` (408,
`REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
interrupted, and the SDK waits up to about 10 more seconds (up to
about 20 when the interrupt has to be retried) for it to stop, as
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

Environment variables are set when the context is created. If the
context vanished, the API's typed `SESSION_NOT_FOUND` error surfaces
unchanged so the caller can recreate the context and decide what code,
if any, is safe to rerun. A run the sandbox ended before the code
reached a kernel raises
`daytona.v2.errors.KernelUnavailableError`, as
`AsyncInterpreterService.run` describes. `timeout` is the
caller wait budget in seconds; `0` waits unbounded. A run whose
budget runs out while queued behind another run in this context
returns a result with `process.reason == "timed_out"` without
starting; a code submission that outlives the budget left raises
`daytona.v2.errors.ClientTimeoutError` (408,
`REQUEST_TIMEOUT`); a run whose budget runs out while it runs is
interrupted, and the SDK waits up to about 10 more seconds (up to
about 20 when the interrupt has to be retried) for it to stop, as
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
