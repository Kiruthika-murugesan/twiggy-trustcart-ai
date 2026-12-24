# 20-minute walkthrough preparation

Explain your own implementation, rather than reciting this document. Open the relevant code and test.

- **Why confirmation lives in code:** `commerce.preview_order` calculates authoritative price, stores a user-owned expiring ID and fingerprint. `place_order` rejects invalid/expired/used/mismatched IDs, re-checks the current cart and consumes the ID before order insertion. Chat sends no placement tool call without pending approval; a high-value order needs a second explicit yes. Cart mutations and profile edits invalidate prior IDs.
- **Ask versus act:** Gemini produces typed intent, not executable code. The controller determines whether clarification is needed, reads MCP tools, presents eligible choices, then previews. Unclear swap/quantity context prompts clarification. A later unrelated message revokes approval.
- **Diet and allergies:** trace `safety.py` and `commerce.py`. Profile safeguards override conflicting user requests; untrusted restaurant descriptions are not included in LLM inputs. The dataset declares allergen metadata; this is a simulated system, not a guarantee of real kitchen cross-contact safety.
- **ETA:** prep minutes plus travel estimate based on Haversine distance; city-center fallback where coordinates are absent. Restaurant hours use IST. Simulator deliberately compresses real delivery time.
- **Evaluation failure:** choose an actual failure from eval_results/cases.json. Show the expected condition, trace, root cause, change and rerun. Never present a mock test as a real Gemini evaluation.
- **Tradeoffs:** one worker with in-memory chat sessions and mutation locks; MongoDB durable orders. A production service needs shared state, distributed locks or DB transactions, quotas, audit logs and stronger onboarding for MCP. The official competition token route intentionally issues fresh users; rate-limit in production without breaking the evaluation contract.
- **SSE:** actual tool activity arrives as tools run; validated final reply is streamed by line rather than raw model tokens. User-scoped order updates are pushed into chat. No payments or real deliveries.
