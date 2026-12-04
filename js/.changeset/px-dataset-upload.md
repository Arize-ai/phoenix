---
"@arizeai/phoenix-cli": minor
---

Add `px dataset upload <file>` to create a dataset from a CSV, JSONL, JSON, or Arrow file, or to add examples to one with `--append`. The format is detected from the file extension and can be overridden with `--file-format`. A file with no rows is refused instead of creating an empty dataset, an append that matches only existing examples says so, and progress output shows the row count, file size, and elapsed time.
