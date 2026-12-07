---
"@arizeai/phoenix-cli": patch
---

Reject a `--max-concurrent` that is not a positive integer on `px trace list`. With `--include-annotations` or `--include-notes`, `0` or a negative value made the command spin forever without finishing, and a non-numeric value silently skipped the annotations; the command now exits with `INVALID_ARGUMENT` and `--max-concurrent must be a positive integer` before sending a request.
