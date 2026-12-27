---
"@arizeai/phoenix-cli": patch
---

Fix `px trace get` dropping spans that fall on later pages. The command stopped paging through project spans as soon as a page contained a matching span, so a trace whose spans crossed a page boundary came back incomplete. It now pages until the cursor is exhausted, filters on the server when given a full trace ID, and keeps client-side prefix matching otherwise.
