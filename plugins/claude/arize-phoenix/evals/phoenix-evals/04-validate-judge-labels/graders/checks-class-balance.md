---
type: regex
target: {source: file, path: validate_judge.py}
match: contains
weight: 0.5
---
[Bb]alance|[Ii]mbalanc|[Bb]ase[ _-]?rate|[Pp]revalence|[Ss]kew|fail\w*[^\n]{0,40}\bpass
