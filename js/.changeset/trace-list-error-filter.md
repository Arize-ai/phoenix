---
"@arizeai/phoenix-cli": minor
---

Add `--error` and `--no-error` flags to `px trace list` to fetch only traces that contain an ERROR span, or only traces with none. Filtering runs on the server, so `--limit` counts matching traces. The flags are mutually exclusive and require Phoenix server >= 20.12.0.
