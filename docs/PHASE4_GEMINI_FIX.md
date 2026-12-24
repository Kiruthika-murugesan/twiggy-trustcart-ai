# Phase 4 Gemini response fix

This is an overlay for the already-installed Phase 4, not a full project.
Extract its contents into the existing twiggy-trustcart-ai folder and allow the
replacement of backend/app/services/genie.py. No .env, dependency, cart or
frontend files are replaced.

## What changed

- The configured Gemini model is asked for a schema-constrained JSON intent.
- The maximum output-token allowance is increased from 1024 to 4096.
- Missing, truncated, blocked, malformed and invalid responses are distinguished.
- All intent failures stop before invoking MCP tools.
- No paid provider or model fallback is configured.

## Windows Command Prompt

From the project root, stop the backend with Ctrl+C, extract this overlay,
then run:

    .venv\Scripts\activate
    python phase4_gemini_diagnose.py
    python -m unittest discover -s backend\tests -p "test_gemini_response.py" -v
    python -m unittest discover -s backend\tests -p "test_genie_phase4.py" -v
    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

The diagnostic makes one real Gemini call using your existing configuration.
It does not print the API key, call MCP, add to the cart, or create orders.
It should print PASS, search, veg, 300 and 30. If it fails, retain the exact
error rather than changing the API key or model blindly. Free-tier quota and
model availability are subject to Google's configured account and model.

Keep Vite running at http://localhost:5173, refresh the page, and submit
"Find vegetarian food under ₹300 within 30 minutes" again.

The 13 new mocked-response tests and 15 existing orchestration tests passed
locally. The user's actual Gemini API credentials and model were not used
in these tests, so the live diagnostic is still required.
