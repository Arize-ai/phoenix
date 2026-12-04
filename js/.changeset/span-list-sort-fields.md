---
"@arizeai/phoenix-client": patch
---

Add the new `sort` fields (`end_time`, `latency_ms`, `name`, `cumulative_llm_token_count_total`, `status_code`) for `GET /v1/projects/{project_identifier}/spans` (`getSpans`), and the `sort` and `order` query parameters for `GET /v1/projects/{project_identifier}/spans/otlpv1` (`spanSearch`), to the generated types.
