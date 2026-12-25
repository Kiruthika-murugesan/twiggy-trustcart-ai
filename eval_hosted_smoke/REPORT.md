### Targeted official-case evaluation

Actual run against the configured API. Fresh synthetic users; simulated orders only.

| Metric | Value |
|---|---:|
| evaluation suite | official_subset |
| total cases | 2 |
| passed | 2 |
| failed | 0 |
| unresolved | 0 |
| task success percent | 100.0 |
| cases with constraint violations | 0 |
| constraint violation count | 0 |
| average mcp tool calls | 14 |
| average commerce helper calls | 0 |
| average latency seconds | 12.54 |
| estimated llm cost usd | 0.0 |
| cost basis | Assumed free-tier account; not verified billing. |

Token usage: {"model_calls": 2, "input_tokens": 1099, "output_tokens": 70, "thought_tokens": 0, "missing_usage": 0}.

A case is unresolved if the API/LLM fails or no eligible match is returned for a positive task. Unresolved cases count against success. Full case checks and replies are in cases.json in this report directory.
