# Twiggy TrustCart AI
India AI Open · Round 2 · AI Engineer Build

A safety-first simulated food-ordering assistant. React + Vite frontend, FastAPI + MongoDB commerce backend, official authenticated MCP SDK, and Gemini intent interpretation. All orders are simulated; no payment or real deliveries.
## Live Deployment

- Frontend: https://twiggy-trustcart-ai.vercel.app
- Backend: https://twiggy-trustcart-ai.onrender.com
- API Documentation: https://twiggy-trustcart-ai.onrender.com/docs
- MCP Endpoint: https://twiggy-trustcart-ai.onrender.com/mcp
- Health Check: https://twiggy-trustcart-ai.onrender.com/api/health

### Evaluator Demo Account

- Email: judge-demo@example.com
- Password: TwiggyDemo2026!

This is a synthetic demo account. All orders are simulated.

### Verified Test Results

| Metric | Local Evaluation | Hosted Smoke Test |
|---|---|---|
| Total intents | 40 | 2 |
| Passed | 33 | 2 |
| Unresolved | 7 | 0 |
| Task success | 82.5% | 100% |
| Detected constraint violations | 0 | 0 |
| Average MCP calls | 9.38 | 14 |
| Average latency | 4.95s | 12.54s |
| Estimated LLM cost | $0 | $0 |

Cost estimates assume free-tier Gemini usage and are not verified billing figures.

- 58 local automated tests passed.
- All 8 public MCP tool schemas were discovered using MCP Inspector.
- Hosted demo login, AI ordering and simulated delivery tracking were verified.

### Limitations

Seven official evaluation intents remain unresolved.
Free-tier hosting may introduce cold-start delays and API quota limits.

The application does not process real payments or food deliveries.
## Feature status
| Requirement | Implementation |
|---|---|
| M1 | Signup/login, Argon2, signed JWT, editable diet/allergen/address/budget profile, user-scoped cart and order queries |
| M2 | Official 120 restaurants, 3,000 dishes and 40 intents; filters, distance-based ETA, cart and simulated lifecycle, closed-restaurant checks |
| M3 | Eight exact typed MCP tools over Streamable HTTP, JWT per user, expiring one-use preview IDs |
| M4 | Gemini structured intent, clarification, follow-up quantity and replacement, cart review and explicit acknowledgment |
| M5 | Backend diet and allergen eligibility, revalidation, preview invalidation, high-value confirmation, untrusted descriptions excluded from model inputs |
| M6 | Repeatable 40-intent live evaluation runner; actual report must be generated before submission |
| G1 | SSE progress, readable tool trace, streamed validated reply |
| G2 | Recent-order preference suggestion on request, revalidated against current profile |
| G3 | Authenticated SSE order-status updates in the chat |

Local Phase 4 search → select → preview → confirm → delivered was demonstrated on Windows. Final-phase changes have regression tests; they require a fresh local and hosted smoke test. No voice, group ordering or payment support is claimed.

## Local setup (Windows CMD)
Requirements: Python 3.11+, Node 20.19+ or 22.12+, MongoDB running locally or Atlas, Gemini API key for a model available in your free quota. Run at repository root. **If upgrading, preserve existing .env and frontend/.env.**

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r backend\requirements.txt
```

For a new install only, copy `.env.example` to `.env` and `frontend/.env.example` to `frontend/.env`. Set private MONGODB_URI, JWT_SECRET_KEY and GEMINI_API_KEY in root .env. Set GEMINI_MODEL to your verified supported model. The project makes Gemini requests only; there is no paid-model fallback. Free quotas and costs depend on your Google API account. Never put Gemini or MongoDB secrets in frontend variables or Git.

```cmd
python -m backend.app.seed_data
python -m pytest backend\tests -q
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Keep the backend open. In another terminal:

```cmd
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. API docs: http://127.0.0.1:8000/docs; dataset status: http://127.0.0.1:8000/api/meta/dataset. Seed counts must be 120, 3000, 40. Test the model alone with `python phase4_gemini_diagnose.py`.

## Demo login and real MCP client

Run `python scripts/create_demo_user.py` while your backend is running to create/verify the intentionally public synthetic judge login:
- Email: judge-demo@example.com
- Password: TwiggyDemo2026!
- No real identity or private data; judges may instead register fresh users. Shared demo history may be visible to other judges using the same account.

For the hosted API, run the same script with `--base-url https://YOUR-BACKEND.onrender.com`. The login is not automatically created by deploying.

The public evaluation contract issues a fresh, isolated user JWT:

```cmd
curl -X POST http://127.0.0.1:8000/api/eval/token -H "Content-Type: application/json" -d "{\"diet\":\"veg\",\"allergens\":[\"peanut\"],\"city\":\"Chennai\",\"budget\":500}"
```

Response: {"token":"..."}. Copy the token to an environment variable (do not post it publicly). Required endpoint: `/mcp` over Streamable HTTP with `Authorization: Bearer TOKEN`.

```cmd
set TWIGGY_TOKEN=PASTE_TOKEN
npx -y @modelcontextprotocol/inspector@v1-latest --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer %TWIGGY_TOKEN%" --method tools/list
```

The above is the Inspector version used in the local demonstration and is deprecated; use an appropriate supported version for future testing. All 8 names must appear: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order. For details, see [MCP setup](docs/PHASE3_MCP_SERVER.md). Use the hosted URL instead of localhost to test deployment, and generate a token on that same host.

## Suggested manual test conversations
- Find vegetarian food under ₹300 within 30 minutes. Choose option 2. Make it two (may exceed budget; should not silently place).
- Choose an eligible single dish, then say "swap it for something less spicy"; choose a valid replacement, review, say "yes".
- "I have a peanut allergy, find me dinner." Check tool activity and live cart. An order must not be made without the preview and explicit yes.
- "Show me my usual" after a past order, revalidate the recommended dishes. "Track my order" after placing.
- Explicitly refuse a preview and attempt a false confirmation ID. Test expired and replayed IDs. Test high-value flow on a dish/quantity actually costing more than ₹2,000: both acknowledgments are required.
- Restaurant opening hours use IST. Dataset distance estimates are not real road routing.

## Evaluation (M6)

In a separate activated terminal with the API running:

```cmd
python scripts\evaluate.py --limit 2 --free-tier --output eval_smoke
python scripts\evaluate.py --limit 40 --free-tier --update-readme
```

The second run creates fresh synthetic users and sends official intents through the real Genie endpoint. It verifies offered dishes, cart and order data against the dataset and records confirmation checks, tool calls, latency, model token usage and estimated cost. Reports: `eval_results/summary.json`, `cases.json`, `cases.csv`, `REPORT.md`. At least 25 actual test cases are required; aim for 40. Free-tier cost is an explicitly labeled assumption, not a verified invoice; remove the flag if uncertain. HTTP errors, quota issues and no-match results are not counted as successes. Avoid peak quota, keep results honest, and identify at least one failure to discuss.

<!-- EVAL_RESULTS_START -->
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
<!-- EVAL_RESULTS_END -->

## Deployment and submission
See [deployment guide](docs/DEPLOYMENT.md) for GitHub, MongoDB Atlas, Render backend, Vercel frontend, required environment variables and hosted verification. Keep the deployed API available through the competition's review period. See [ARCHITECTURE.md](ARCHITECTURE.md) for data model and security tradeoffs and [walkthrough notes](docs/WALKTHROUGH.md).

## AI usage log
ChatGPT assisted with design, implementation of incremental project phases, Gemini response parsing, regression tests, the evaluation harness, deployment guide and documentation. The project owner ran Phase 3 MCP Inspector and Phase 4 browser tests on their own environment. Final source, dependency installation, evaluation results and live deployment must be verified by the project owner, who should understand and be able to explain the shipped implementation. Update this log with your actual testing and changes.
