---
type: regex
target: {source: file, path: validate_judge.py}
match: contains
weight: 0.25
---
[Rr]ecall|[Pp]recision|[Ss]ensitivity|[Ss]pecificity|\bTPR\b|\bTNR\b|\btpr\b|\btnr\b|[Ff]alse[ _-]?positive[ _-]?rate|[Ff]alse[ _-]?discovery
