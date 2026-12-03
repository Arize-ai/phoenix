---
type: regex
target: {source: file, path: validate_judge.py}
match: contains
weight: 0.5
---
[Cc]lass[- ]?balance|[Ii]mbalanc|[Bb]ase[ _-]?rate|[Pp]revalence|[Ss]kew|\bbalanced\b|\d+\s+fail\w*\s*,?\s*(and\s+)?\d+\s+pass
