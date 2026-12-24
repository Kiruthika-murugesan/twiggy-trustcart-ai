# Phase 3 — Twiggy Genie MCP Server

## What this phase adds

The FastAPI application now exposes the official MCP Python SDK over **Streamable HTTP** at:

```text
http://127.0.0.1:8000/mcp
```

The MCP server reuses the exact same MongoDB-backed services as the REST commerce API. It does not create a second implementation of pricing, diet/allergen checks, cart logic, or order confirmation.

## Required tools

| Tool | Inputs | Behaviour |
|---|---|---|
| `search_restaurants` | `city`, `cuisine`, `query`, `veg`, `max_price`, `min_rating`, `max_eta_minutes`, `open_only`, `limit` | Applies the authenticated profile and the same restaurant filters as the REST API. Restaurant descriptions are excluded from the returned data because descriptions are untrusted text. |
| `get_menu` | `restaurant_id`, optional `max_price`, optional `max_eta_minutes` | Returns only dishes eligible for the authenticated user's diet and allergens. |
| `add_to_cart` | `dish_id`, optional `quantity` | Adds an eligible item to that user's cart; all backend checks run again. |
| `view_cart` | none | Returns only the authenticated user's cart and server-calculated totals. |
| `preview_order` | none | Revalidates the cart and returns a 10-minute, one-use, user-bound confirmation ID. |
| `place_order` | `confirmation_id`, optional `high_value_confirmed` | Requires an unexpired confirmation belonging to this user and an unchanged cart. Orders above ₹2,000 also require `high_value_confirmed=true`. |
| `track_order` | `order_id` | Returns tracking information only for an order belonging to this user. |
| `cancel_order` | `order_id` | Cancels only this user's order while its lifecycle state permits cancellation. |

The function signatures use Python type hints and Pydantic `Field` metadata to publish typed input schemas. Pydantic output models publish structured output schemas.

## Authentication contract

The MCP endpoint accepts the same JWT bearer token issued by:

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `POST /api/eval/token`

Send it on every MCP request as:

```http
Authorization: Bearer <token>
```

New JWTs include the MCP resource URL in `aud`. `JwtTokenVerifier` validates the JWT signature/expiry, checks the token type and audience, then checks that the referenced user still exists. The SDK's `get_access_token()` supplies the subject to tool handlers; each handler loads that exact user and scopes every operation to their `user_id`.

### Get a competition test token

Open `http://127.0.0.1:8000/docs`, execute `POST /api/eval/token` with:

```json
{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Chennai",
  "budget": 500
}
```

Copy the response's `token` value and use it as the MCP Bearer token. Generate a fresh token after installing Phase 3; older tokens created before the audience claim was added will not authenticate to `/mcp`.

## Confirmation security

`preview_order` calls the Phase 2 commerce service, which stores a UUID confirmation tied to:

- the authenticated `user_id`;
- a server-calculated cart fingerprint (restaurant, dishes, quantities, and prices);
- an expiry timestamp (10 minutes);
- an unused/consumed state.

`place_order` calls the same service. It rejects missing, expired, consumed, other-user, or stale-cart confirmation IDs. A successful confirmation is atomically marked consumed before the order is created. The MCP tool description also tells the model to show the complete preview and wait for the user to say yes; Phase 4 will enforce this in Genie’s conversation state and UI as well.

## Run locally on Windows CMD

From the repository root, open a terminal and activate your existing environment:

```cmd
.venv\Scripts\activate
python -m pip install -r backend\requirements.txt
```

Restart the backend:

```cmd
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

The startup log should include:

```text
Twiggy MCP Streamable HTTP endpoint ready at /mcp.
```

The MCP SDK v2 is mounted into the same FastAPI app. The FastAPI lifespan starts the MCP session manager; do not run the server module separately.

## Allow the local Inspector origin

The Inspector browser UI commonly runs at `http://localhost:6274`. In your existing root `.env`, add that origin to the current `CORS_ORIGINS` list so the outer FastAPI CORS middleware does not block the browser request:

```env
CORS_ORIGINS=["http://localhost:5173","http://localhost:6274","http://127.0.0.1:6274"]
```

Keep any other trusted development origins you actually use. Restart FastAPI after editing `.env`. The MCP transport has its separate `MCP_ALLOWED_ORIGINS` allowlist as well.

## Test with MCP Inspector

The current official MCP Inspector requires Node.js `22.23.4+`, `24.22.1+`, or `26.12.1+`. The Node `22.20.0` version used for the initial React setup is below that Inspector requirement; update Node to a supported version before launching the current Inspector. This does not affect the already-working Phase 1/2 app.

1. Keep the FastAPI backend running.
2. In a **second** CMD terminal, launch the Inspector:

   ```cmd
   npx -y @modelcontextprotocol/inspector
   ```

3. Open the exact local Inspector URL printed in the terminal.
4. Add a server using transport **Streamable HTTP** and URL `http://127.0.0.1:8000/mcp`.
5. In that server's **Headers** settings, add key `Authorization` and value `Bearer PASTE_FRESH_TOKEN_HERE`. Do not share this token in screenshots or chat.
6. Connect and open **Tools**. Verify the eight exact tool names above.
7. Call `search_restaurants` with `city="Chennai"`, `veg=true`, `max_price=300`, `max_eta_minutes=30`, and `open_only=true`.
8. Use an eligible returned dish ID with `add_to_cart`, then call `view_cart`, `preview_order`, and only after reviewing the preview call `place_order` with its `confirmation_id`.
9. Use the returned `order_id` with `track_order`; `cancel_order` is available while the order is still `PLACED` or `ACCEPTED`.

For a command-line smoke test after upgrading Node, use the Inspector CLI. Replace `PASTE_FRESH_TOKEN_HERE` locally; avoid pasting the token into a public log or sending it to anyone:

```cmd
npx -y @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --protocol-era modern --header "Authorization: Bearer PASTE_FRESH_TOKEN_HERE" --method tools/list
```

The CLI should return the tools list. The required connection values are transport `Streamable HTTP`, URL `/mcp`, and the `Authorization: Bearer <token>` header.

## Security tests to perform manually

- Call `/mcp` with no token: expect HTTP `401` before any tool is available.
- Call `/mcp` with a random/expired token: expect HTTP `401`.
- Use a valid token for user A, then try to track an order ID owned by user B: the tool must return not found.
- Try to add a dish that violates the user's diet or allergen profile: the tool must fail with the Safety Shield error.
- Call `place_order` with a random confirmation ID: it must fail.
- Preview as user A and try using that confirmation ID with user B's token: it must fail.
- Reuse a confirmation ID after a successful order: it must fail.
- Change the cart after preview and try the old confirmation: it must fail and request a new preview.

## Deployment configuration

In the deployed backend `.env`, set `MCP_PUBLIC_URL` to the public API origin, with no `/mcp` suffix, for example:

```env
MCP_PUBLIC_URL=https://your-api-host.example
MCP_ALLOWED_HOSTS=["your-api-host.example","your-api-host.example:*"]
MCP_ALLOWED_ORIGINS=["https://your-frontend-host.example"]
```

Also add the deployed frontend origin to `CORS_ORIGINS`. The JWT audience and MCP resource URL are derived from `MCP_PUBLIC_URL`, so set it before issuing tokens. Do not leave the local `127.0.0.1` value in production. Never commit `.env` or paste real production secrets into screenshots.

## Files added or updated

- `backend/app/mcp/server.py` — MCP server, JWT verifier, and eight tools.
- `backend/app/mcp/schemas.py` — typed structured output models.
- `backend/app/core/config.py` — MCP URL and transport allowlists.
- `backend/app/core/security.py` — adds the MCP resource audience to newly issued JWTs.
- `backend/app/main.py` — mounts Streamable HTTP at `/mcp` and starts the SDK session manager in the app lifespan.
- `backend/requirements.txt` — official MCP Python SDK and Windows timezone database dependency.
