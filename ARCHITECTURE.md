# Architecture – Twiggy TrustCart AI

## Product goal

Build a food-ordering product where an AI assistant can discover restaurants, manage a cart and place orders through a shared MCP tool interface. Every security-sensitive operation is validated by the backend.

## Current implementation architecture (Phases 1 and 2)

```mermaid
flowchart TD
    U[User / Browser] --> FE[React + Vite frontend]
    FE -->|HTTP + JWT| API[FastAPI application]
    API --> AUTH[Auth and Profile routes]
    API --> COM[Restaurant, Menu, Cart and Order routes]
    API --> SYS[Health and Dataset routes]
    AUTH --> SEC[Argon2 password hashing + JWT]
    COM --> SAFE[Diet / allergen / open-hours / ETA checks]
    SAFE --> DB[(MongoDB)]
    AUTH --> DB
    SYS --> DB
    SEED[Dataset import script] -->|validated JSON upserts| DB
    SIM[Background order simulator] --> DB
    DATA[Official JSON / CSV dataset] --> SEED
```

## Planned complete architecture

```mermaid
flowchart TD
    USER[User] --> GENIE[Genie web agent]
    EXT[External MCP client] --> MCP[MCP Streamable HTTP server]
    GENIE --> MCP
    MCP --> AUTH[Bearer token / user identity]
    AUTH --> GUARD[Backend safety and ownership checks]
    GUARD --> API[Twiggy Commerce API]
    API --> DB[(MongoDB)]
    GENIE --> LLM[LLM tool-calling layer]
    LLM --> GENIE
    SIM[Order status simulator] --> DB
```

## Database collections

| Collection | Phase | Purpose | Key fields |
|---|---|---|---|
| `users` | 1 | Identity and profile | `user_id`, `email`, `password_hash`, `profile` |
| `restaurants` | 1 | Official restaurant catalogue | source `id`, `city`, `is_open`, coordinates |
| `dishes` | 1 | Official menu catalogue | source `id`, `restaurant_id`, `veg_type`, `allergens`, `price` |
| `intents` | 1 | Official evaluation scenarios | `id`, `profile`, `text`, `expect` |
| `carts` | 2 | Per-user cart (unique user index) | `user_id`, `items`, `updated_at` |
| `orders` | 2 | Per-user order and lifecycle | `order_id`, `user_id`, `status`, `items`, `timeline` |
| `confirmations` | 2/3 | One-time order authorization | `confirmation_id`, `user_id`, cart hash, expiry, consumed time |
| `conversations` | 4 | Agent conversation state | `conversation_id`, `user_id`, messages |
| `preferences` | 4 | Explicitly saved food preferences | `user_id`, preference records |

## Authentication and user isolation

- Passwords are hashed with Argon2; raw passwords are never stored.
- The server signs JWT access tokens with a secret loaded from environment variables.
- Each token's `sub` is the server-generated `user_id`.
- Protected endpoints resolve the current user from the token; client-supplied user IDs must not be used as authority.
- Evaluation tokens create a fresh synthetic user on every call.
- Later cart, order and confirmation queries must include the authenticated `user_id` in their database filters.

## Dataset import

- Dataset source files are stored under `data/`.
- The importer validates expected record counts, fields, unique IDs and dish-to-restaurant references.
- It upserts by the exact source IDs to preserve evaluation references.
- Restaurant descriptions are imported as untrusted text. They are never executable instructions.

## Key trade-offs

- **MongoDB instead of SQL:** already available in the developer environment; the challenge permits any database. Collections map naturally to JSON source records. Unique and compound indexes support lookups. We will enforce ownership and invariants in service code and tests.
- **FastAPI:** typed request validation, generated OpenAPI docs and a straightforward Python ecosystem for AI/MCP.
- **React + Vite:** lightweight frontend and quick local iteration.
- **Backend-owned safety:** LLM output is not trusted for diet, allergen, budget, ownership, restaurant-open or order-confirmation rules.
- **No premature AI dependency in Phase 1:** account/profile/data foundations can be tested deterministically before connecting a model.

## Implemented order confirmation invariant

`place_order` will only create an order if the backend finds a confirmation record that:

1. belongs to the authenticated user;
2. has not expired;
3. has not already been consumed;
4. references the current immutable preview (cart contents, quantities and calculated total);
5. passed all server-side safety checks at preview time and is revalidated at placement time.

The confirmation is atomically marked consumed with a conditional update before order insertion to prevent replay/double placement. A failed order insert fails closed; the user can create a new preview. The cart fingerprint includes restaurant, item IDs, quantities and server-calculated line prices/totals.


## Phase 2 commerce behaviour

- Restaurant search always applies the authenticated profile's food constraints; optional filters can narrow but not loosen them.
- A vegetarian profile only receives `veg` dishes; an eggetarian profile can receive `veg`/`egg`; a Jain profile requires `veg` and `jain_friendly=true`; a non-vegetarian profile can receive all categories.
- Allergen aliases are canonicalized (for example, `peanuts` → `peanut`, `milk` → `dairy`). Dish insertion and order preview both re-check constraints.
- Travel ETA = preparation minutes + estimated travel minutes. Travel minutes use Haversine distance and a documented 20 km/h estimate. Without user coordinates, the city-centre coordinate is used as an estimate, not as a precise address location.
- Restaurant orderability requires the dataset `is_open` flag and the current Asia/Kolkata time to fall within `open_hours`. Overnight hours such as `18:00-02:00` are supported.
- The simulator progresses orders through `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`. Demo waits are intentionally short and documented in `docs/PHASE2_COMMERCE_API.md`.


## Phase 3 — MCP integration

```text
MCP-capable assistant / MCP Inspector
              |
              | Streamable HTTP + Authorization: Bearer JWT
              v
       FastAPI host application
              |
              v
       MCP SDK resource server (/mcp)
              |
              | JwtTokenVerifier validates signature, expiry, type, aud,
              | checks active user record; tools obtain subject per request
              v
       Eight typed MCP tools
              |
              | reuse the exact same Python service functions
              v
       Commerce / Safety / Delivery services
              |
              v
          MongoDB
```

The MCP layer is an adapter, not a second commerce implementation. This reduces divergence between REST and MCP behaviour. Each tool resolves the authenticated JWT subject to a MongoDB user and passes that user into the existing service functions. The service layer scopes carts, confirmations and orders by `user_id`.

The `search_restaurants` MCP result deliberately omits restaurant `description` text because the supplied dataset contains untrusted descriptions with prompt-injection instructions. The backend therefore does not feed those descriptions to an LLM through this tool. Diet, allergen, open-hours, price and confirmation rules remain enforced below the model layer.

Newly issued JWTs carry the MCP resource URL in `aud`. `JwtTokenVerifier` checks that audience before creating an MCP `AccessToken`; the SDK then requires the `twiggy:access` scope. `MCP_PUBLIC_URL`, `MCP_ALLOWED_HOSTS`, and `MCP_ALLOWED_ORIGINS` must be configured for the actual public deployment hostname.

The host FastAPI lifespan explicitly enters `mcp_server.session_manager.run()` because the MCP app is mounted into the host application. The Streamable HTTP sub-application is mounted last at the root ASGI path so its internal `/mcp` endpoint and OAuth protected-resource metadata route remain available without shadowing the REST routes or `/docs`.

## Final implementation additions

```mermaid
flowchart LR
  U[React / Vercel] -->|JWT + SSE| G[Genie controller / FastAPI]
  U -->|JWT REST| C[Commerce services]
  X[MCP-capable assistant] -->|Streamable HTTP + bearer| M[Eight typed MCP tools]
  G -->|Structured intent| L[Gemini]
  G -->|Authenticated internal MCP| M
  M --> C
  G -->|Validated quantity and swap helpers| C
  C --> D[(MongoDB Atlas)]
  S[Order simulator] --> D
  D -->|User-scoped order events| U
```

The public MCP tool names are unchanged. UI-specific quantity and atomic replacement helpers call the same commerce service and are separately labeled in traces. Prompts never authorize orders; typed intent is interpreted by a deterministic controller that stores pending approval and checks the actual cart. Cart mutations validate before persistence, invalidate outstanding previews, use one-process striped locks per user, and re-read the current user inside that lock; profile edits invalidate previews under the same lock. Conditional confirmation consumption blocks repeat use. These are single-worker protections, **not a distributed transaction guarantee**. A crash between confirmation consumption and database writes may require manual recovery. Use MongoDB transactions and idempotency records before scaling.

SSE provides incremental tool activity, validated text lines and live order status, not raw LLM token streaming. Preference suggestions read past user orders and re-run current constraints. The evaluation runner observes actual public REST outcomes and independently checks catalog IDs, prices, profile policies, budgets and confirmation state. Its rubric approximates the provided expected-outcome fields; unresolved runs are never successes. See README for measured results after a live run.
