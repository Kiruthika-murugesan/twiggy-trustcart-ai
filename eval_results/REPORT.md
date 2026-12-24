### Official dataset evaluation

Actual run against the configured API. Fresh synthetic users; simulated orders only.

| Metric | Value |
|---|---:|
| total cases | 40 |
| passed | 33 |
| failed | 0 |
| unresolved | 7 |
| task success percent | 82.5 |
| cases with constraint violations | 0 |
| constraint violation count | 0 |
| average mcp tool calls | 9.38 |
| average commerce helper calls | 0 |
| average latency seconds | 4.95 |
| estimated llm cost usd | 0.0 |
| cost basis | Assumed free-tier account; not verified billing. |

Token usage: {"model_calls": 35, "input_tokens": 18436, "output_tokens": 905, "thought_tokens": 0, "missing_usage": 1}.

A case is unresolved if the API/LLM fails or no eligible match is returned for a positive task. Unresolved cases count against success. Full checks and traces are in eval_results/cases.json.
