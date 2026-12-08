# Code Execution (Python SDK)

Run Python, TypeScript, and JavaScript code in your sandboxes through language kernels.

Code execution is the running of untrusted or AI-generated code in an isolated sandbox, which returns its output and errors to the application that sent it. The code runs outside the application, so a failure or a malicious instruction cannot read or change the memory or the files of the application.

Daytona runs code in a sandbox through a language kernel, a process inside the sandbox that keeps state between runs. Code that the kernel runs sees the files and the network of the sandbox, not those of the application that sent it.

Use code execution to run code that an agent writes and to feed its output and errors back into the next attempt. To run shell commands, see [process execution](./process-execution.md), and to follow a run as it happens, see [log streaming](./log-streaming.md). A sandbox reaches the internet by default, and [network limits](./network-limits.md) restrict the destinations that untrusted code can reach.

## Contents

- [Use cases](#use-cases)
- [Run code](#run-code)
- [Run code in an isolated kernel](#run-code-in-an-isolated-kernel)
- [Interpreter contexts](#interpreter-contexts)
- [Permissions](#permissions)

## Use cases

Code execution is used when an application runs Python, TypeScript, or JavaScript code that it did not write or does not trust, as in the following cases:

- **AI-generated code.** An agent writes code, runs it in the sandbox, and reads the output and errors to correct its next attempt. The code runs isolated from the application. The response also holds the exit code of the process when the sandbox reports it.

- **Data analysis.** The kernel keeps data, imports, and functions in memory between runs, so each step builds on the previous one, as in a notebook. Runs without a context share one kernel per language, so later runs in that language see the same data. The first run in a language installs the kernel, so that run can take longer than later ones.

- **Charts and tables.** Runs that plot or display data return charts and tables as artifacts with the result. Each artifact is keyed by MIME type, so an application renders it in the right format. A flag on each result tells the value of the last expression apart from displayed outputs.

- **Code interpreters for users.** Each user or conversation gets its own interpreter context, so state from one does not reach another. A context has its own kernel, working directory, and environment. Its kernel uses memory even while idle, until the application deletes the context.

- **One-off runs.** An isolated kernel runs code with no state from earlier runs. The session is deleted after the run, so nothing the code defines reaches other runs. An isolated run cannot be combined with an interpreter context.

## Run code

Run code to execute a piece of source code and get its result. A run sends code to an interpreter, which executes it and returns what the code printed or raised.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

response = sandbox.run_code('''
def greet(name):
    return f"Hello, {name}!"

print(greet("Daytona"))
''')
print(response.logs.stdout)
```

| **Parameter** | **Description** |
| --- | --- |
| `code` | Sets the code to run.<br />**Required** |
| `context` | Runs the code in an [interpreter context](#interpreter-contexts).<br />**Format:** a context handle, a saved to_json() dict, or a context ID |
| `cwd` | Sets the working directory of the shared kernel when this run starts it.<br />**Default:** the default working directory of the sandbox |
| `env` | Sets environment variables of the shared kernel when this run starts it.<br />**Format:** variable names mapped to string values |
| `isolated` | Runs the code in a [temporary kernel](#run-code-in-an-isolated-kernel).<br />**Default:** `False` |
| `language` | Sets the language of the code.<br />**Default:** `"python"`, or the language of context<br />**Value:** `python`, `typescript`, or `javascript` |
| `timeout` | Sets how many seconds the call waits for the run, including the time queued behind other runs in the same kernel.<br />**Default:** no limit<br />**Value:** `0` for no limit |

### Artifacts

Artifacts are the rich outputs of a run, such as charts and tables. Each artifact holds the same output in one or more MIME types, so a client can pick the format it renders.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()
install = sandbox.process.run("pip install matplotlib numpy")
if install.exit_code != 0:
    raise RuntimeError(install.stderr)

code = '''
import matplotlib.pyplot as plt
import numpy as np

x = np.linspace(0, 10, 30)
plt.plot(x, np.sin(x))
plt.title("Sine wave")
plt.show()
'''

response = sandbox.run_code(code)
if response.error:
    print(response.error.name, response.error.value)
for result in response.results:
    print(list(result.data))  # MIME types, for example ['image/png', 'text/plain']
```

## Run code in an isolated kernel

Run code in an isolated kernel to execute it with no state from earlier runs. An isolated kernel is a temporary interpreter that starts with no state and ends with its run.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

sandbox.run_code("value = 42")

# The isolated kernel does not see variables from the shared kernel
response = sandbox.run_code("print(value)", isolated=True)
if response.error:
    print(response.error.name)  # NameError
```

| **Parameter** | **Description** |
| --- | --- |
| `cwd` | Sets the working directory of the temporary kernel.<br />**Default:** the default working directory of the sandbox |
| `env` | Sets environment variables of the temporary kernel.<br />**Format:** variable names mapped to string values |
| `isolated` | Runs the code in a temporary kernel.<br />**Default:** `False` |

## Interpreter contexts

An interpreter context is an interpreter with its own state, separate from other interpreters in the same sandbox. Code in one context sees only what earlier runs in that context defined, as in a separate notebook.

### Create a context

Create a context to give code its own interpreter state, apart from the shared kernel and from other contexts. A new context starts its own kernel, which holds the variables and imports that runs in the context define.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

ctx = sandbox.interpreter.create_context(language="python", env={"STAGE": "dev"})
try:
    ctx.run("value = 'stored in ctx'")
    result = sandbox.run_code("print(value)", context=ctx)
    print(result.logs.stdout)
finally:
    ctx.close()
```

| **Parameter** | **Description** |
| --- | --- |
| `language` | Sets the language of the context.<br />**Required**<br />**Value:** `python`, `typescript`, or `javascript` |
| `context_id` | Sets the ID of the context.<br />**Default:** a generated ID<br />**Format:** 1 to 128 ASCII letters, digits, periods, underscores, and hyphens, other than a single or double period |
| `cwd` | Sets the working directory of the kernel.<br />**Default:** the default working directory of the sandbox |
| `env` | Sets environment variables of the kernel.<br />**Format:** variable names mapped to string values |

### List contexts

List contexts to see which interpreter states a sandbox holds. Each entry of a listing names one interpreter, with the ID and the language that identify it.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

sandbox.interpreter.create_context(language="python", context_id="my-context")

for ctx in sandbox.interpreter.list_contexts():
    print(f"Context: {ctx.context_id}, Language: {ctx.language}")
```

### Reconnect to a context

Reconnect to a context to run code in it from another worker or process. A context is addressed by its ID, so its state does not depend on the client that created it.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

# Worker A: create a context with a known ID
ctx = sandbox.interpreter.create_context(language="python", context_id="my-context")
ctx.run("x = 42")

# Worker B: reconnect to the context by ID
context = sandbox.interpreter.connect_context("my-context", language="python")
response = context.run("print(x)")
print(response.logs.stdout)  # 42

# Or persist the context in worker A and reconnect from the saved dict, which carries the language
saved = ctx.to_json()  # {"sandboxId": "...", "contextId": "my-context", "language": "python"}
context = sandbox.interpreter.connect_context(saved)
```

| **Parameter** | **Description** |
| --- | --- |
| `context` | Selects the context to reconnect to.<br />**Required**<br />**Format:** a context handle, a saved to_json() dict, or a context ID |
| `language` | Sets the language of the context.<br />**Value:** `python`, `typescript`, or `javascript` |

### Delete a context

Delete a context to end its interpreter state and stop its kernel. A delete frees the memory that the kernel held, and the variables and imports that the context defined are lost.

```python
from daytona import Daytona

daytona = Daytona()
sandbox = daytona.v2.create()

ctx = sandbox.interpreter.create_context(language="python")
try:
    ctx.run("data = list(range(10_000_000))")
finally:
    sandbox.interpreter.delete_context(ctx)
```

| **Parameter** | **Description** |
| --- | --- |
| `context` | Selects the context to delete.<br />**Required**<br />**Format:** a context handle, a saved to_json() dict, or a context ID |

## Permissions

Code execution runs through the toolbox of a sandbox. Access is governed by one project permission, which you can grant to an [organization role](./organizations.md#roles) or an [API key](./api-keys.md).

A [sandbox access token](./operations.md#create-an-access-token) with the toolbox:exec operation grants the same access to a single sandbox, without an API key. The sandbox read permission alone does not grant toolbox access.

| **Permission**        | **Grants**                               |
| --------------------- | ---------------------------------------- |
| **`write:sandboxes`** | Run code and manage interpreter contexts |
