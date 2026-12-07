---
"@arizeai/phoenix-cli": patch
---

Reject an invalid `--limit` on `px dataset list`, `px prompt list`, `px experiment list`, `px annotation-config list`, `px project list` and `px project get`. A non-numeric value or `0` used to be treated as no limit and fetched every page, and a negative value was sent to the server; these commands now exit with `INVALID_ARGUMENT` and `--limit must be a positive integer`, as `px prompt-versions list` and `px dataset-versions list` already did.
