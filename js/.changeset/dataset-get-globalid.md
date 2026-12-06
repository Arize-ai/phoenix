---
"@arizeai/phoenix-cli": patch
---

Accept base64 GlobalIDs (e.g. `RGF0YXNldDox`) as dataset identifiers in every command that takes a dataset name or ID: `px dataset get`, `px dataset delete`, `px dataset-versions list`, and `px experiment list --dataset`. The server returns dataset IDs as Relay GlobalIDs, but the CLI previously only recognized hex strings as IDs, so every real dataset ID fell through to name resolution and failed. Hex identifiers remain supported.
