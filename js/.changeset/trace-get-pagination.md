---
"@arizeai/phoenix-cli": patch
---

Fix `px trace get` dropping spans that fall on later pages. The command stopped paging as soon as a page contained a matching span, so a trace whose spans crossed a page boundary came back incomplete. It now filters on the server by trace ID and pages until the cursor is exhausted. `px trace get` no longer accepts a partial trace ID: pass the full trace ID.
