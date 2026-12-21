# ProcessExitAction (TypeScript SDK reference)

## CancelProcessExitActionOptions

Options of `sandbox.cancelProcessExitAction()`.

**Properties**:

- `ifMatch?` _string \| null_ - The `id` of the action to cancel: only that action is cancelled, and
  another one armed since is refused (`PreconditionFailedError`). Omitted
  or `null`, the armed action is read first and cancelled.

***

## CreateProcessExitActionOptions

Options of `sandbox.createProcessExitAction()`.

**Properties**:

- `pid` _number_ - The id of a process running in the sandbox (`ProcessInfo.pid` of a started process).
- `action` _ProcessExitActionKind_
- `delaySeconds?` _number_ - Whole seconds to wait after the process exits before the action runs, 0 to 86400; default 0.
