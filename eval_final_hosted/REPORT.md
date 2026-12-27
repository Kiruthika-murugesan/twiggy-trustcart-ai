### Official dataset evaluation

Actual run against the configured API. Fresh synthetic users; simulated orders only.

| Metric | Value |
|---|---:|
| evaluation suite | official_full |
| total cases | 40 |
| passed | 34 |
| failed | 0 |
| unresolved | 6 |
| task success percent | 85.0 |
| cases with constraint violations | 0 |
| constraint violation count | 0 |
| average mcp tool calls | 9.35 |
| average commerce helper calls | 0 |
| average latency seconds | 7.92 |
| estimated llm cost usd | 0.0 |
| cost basis | Assumed free-tier account; not verified billing. |

Token usage: {"model_calls": 35, "input_tokens": 24505, "output_tokens": 1046, "thought_tokens": 0, "missing_usage": 0}.

A case is unresolved if the API/LLM fails or no eligible match is returned for a positive task. Unresolved cases count against success. Full case checks and replies are in cases.json in this report directory.
