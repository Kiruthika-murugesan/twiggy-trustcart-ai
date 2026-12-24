# Phase 4 — Twiggy Genie powered by Gemini and MCP

## Install direct-extraction update (Windows CMD)

1. Stop Uvicorn and Vite if they are running (Ctrl+C in each terminal). Keep a backup of your current project folder.
2. Download the Phase 4 ZIP. Open it: the first-level folders are backend, frontend and docs. Extract its contents into **C:\Users\HP\Desktop\TCS CODES\twiggy-trustcart-ai**, not into a new subfolder. Accept Replace for the matching code and documentation files. Do not delete the existing project.
3. The ZIP excludes .env, frontend/.env, .venv, data, and node_modules. Your Gemini key/model, MongoDB configuration and database remain untouched. You do not need to seed the data again. All eight existing Phase 3 MCP tools remain unchanged.
4. Open CMD in the existing project root:

   ```cmd
   cd /d "C:\Users\HP\Desktop\TCS CODES\twiggy-trustcart-ai"
   .venv\Scripts\activate
   python -m unittest discover -s backend\tests -p test_genie_phase4.py -v
   ```

   Expected: 15 tests, OK. No live Gemini requests are made by these tests.

5. Start your backend in the same terminal:

   ```cmd
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```

6. Open a NEW terminal:

   ```cmd
   cd /d "C:\Users\HP\Desktop\TCS CODES\twiggy-trustcart-ai\frontend"
   npm install
   npm run dev
   ```

   Open the URL Vite prints (typically http://localhost:5173). If Vite uses an unexpected port, configure CORS for that exact origin in your root .env and restart backend. Log in again to obtain a current MCP-audience-bound token, and select **Open Genie chat**.

## Demonstration

- Ask "Find vegetarian food under ₹300 within 30 minutes" using a test account whose saved profile permits vegetarian dishes.
- Select an option. Review the actual server-calculated total, quantity and delivery estimate.
- Ask "make it two" only if the revised total meets the original budget. A fresh preview is required; exceeding the original ceiling leaves the cart unchanged.
- Choose Not now or say no. This cancels the confirmation, not the cart. No order is created.
- Ask "preview my cart". Review, then explicitly say yes only in your local **simulated** dataset. A total above ₹2,000 also requires an additional yes.
- Ask "Track my last order". To test cancellation, ask "Cancel my last order" before the simulated order reaches a non-cancellable state.
- Expand **Tool activity** to see actual MCP calls and the result of each call. Quantity editing uses the existing commerce service and is labelled separately, not presented as an additional MCP tool.
- Use the manual dashboard for multi-item editing, removal or clearing an existing cart, or provide an order ID for orders placed outside this chat.
- If no matching restaurants are open, use a time within dataset opening hours (IST), or try a different dish or another permitted price limit. Restrictions are never silently relaxed.

## API configuration

Your successful Gemini HTTP 200 smoke test means your key and model worked previously. Keep the current variables in the root .env. The server reads GEMINI_API_KEY and GEMINI_MODEL; it never sends your key to the browser or enables billing. Quota and free-tier availability depend on your Google AI Studio project. If requests return HTTP 429, wait before retrying. Do not turn on billing for this challenge if your budget is ₹0.

MCP_INTERNAL_URL defaults to http://127.0.0.1:8000/mcp; only set it if the deployment topology requires it. The backend must use a trusted internal endpoint. Do not let the client choose it.

The API route is POST /api/genie/chat (Bearer authentication), with JSON message and a UUID chat_id. Its reply includes optional options, cart, confirmation status, order, and actual tool trace. It never returns the confirmation ID. The same user token is passed to the existing MCP SDK (v2.4.0, using its httpx2 transport).

## Verification

- The 15 unit tests exercise confirmation gating, expiry, replay, double-confirmation, dietary/allergen and budget constraints, flow orchestration, and SDK v2 structured/error responses.
- An integration check against the supplied Phase 3 FastAPI and MCP SDK v2.4.0 source used synthetic in-memory data, stubbed Gemini intent responses and a real Streamable HTTP connection. It verified all eight MCP tools and authenticated chat search → menu → choose → add → preview → quantity update → confirm → track → cancel, with duplicate confirmation refused. Password hashing and a live MongoDB connection were not tested in that isolated environment.
- Your local live Gemini/MongoDB test, browser build, all 40 intent evaluations and deployment are not yet verified.

## Scope and limitations

Chat state is held in memory per authenticated user and chat ID. Use one backend worker for this local demo. A browser reload, server restart, or an expired preview requires fresh confirmation. The original backend still enforces user ownership, restaurant opening, profile diet/allergens, server pricing, expiring confirmation IDs and unchanged cart fingerprints. A new chat does not inherit another chat's approval. The controller processes only exact affirmative phrases separately from the model; the model cannot directly issue place_order.

The model is used for intent interpretation, not prices or order authorization. The user's typed messages and non-identifying previous intent/options are sent to Gemini; avoid entering payment details, personal identifiers or private information. The server does not send saved profile addresses, auth tokens or the database user ID to Gemini. Chat restrictions are checked against the available dataset; real-world allergen cross-contact is not verified. Unrecognized cuisine or unsupported vegan labels may yield no results. The app does not claim a real-world allergy-free guarantee. It uses one selected dish at a time for a new chat order; existing cart items should be edited using the manual dashboard for multi-dish orders. Trace appears when each request finishes rather than token-by-token streaming.

This is a local simulated food-ordering application. No payment or real delivery service has been added.
