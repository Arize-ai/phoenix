---
"@arizeai/phoenix-cli": patch
---

fix(cli): validate `--file` `invocation_parameters` in `px prompt create`, preserve plain-text 422 error details, warn on stderr when dropping file parameters or replacing file messages, and hint when `--file` contains a REST `data` wrapper
