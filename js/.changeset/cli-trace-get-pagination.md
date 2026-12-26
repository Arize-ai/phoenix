---
"@arizeai/phoenix-cli": patch
---

Fix `px trace get` stopping pagination after the first page that contains a matching span, which silently dropped spans of traces that crossed a page boundary.
