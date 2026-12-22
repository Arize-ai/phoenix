---
"@arizeai/phoenix-client": patch
---

Fill `F_STRING` prompt variables in one pass, so a value that contains `{name}` for another variable is no longer filled in a second time, and a variable name with characters such as `.` or `(` matches only itself instead of being read as a regular expression.
