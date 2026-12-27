# Architecture — Twiggy TrustCart AI

**India AI Open · Round 2 · AI Engineer (Build)**

A safety-first, simulated food-ordering platform that exposes the same commerce capabilities to its own Genie web assistant and external Model Context Protocol (MCP) clients.

This document describes the implemented system through the wallet, customer-experience and Web Push upgrade (feature commit `6a63e12`). It replaces the earlier phase-based architecture proposal with the current implementation. All orders, balances and deliveries are simulated; no real payment processing is implemented.

For installation, evaluator credentials and measured evaluation reports, see [README.md](README.md).

## 1. System goals and design principles

- Allow signed-in users to discover dishes across the official catalogue using natural language, conventional search, or an MCP-capable assistant.
- Keep authentication, catalogue pricing, food eligibility, ownership and order authorization in deterministic backend code.
- Require explicit user approval and a valid, unexpired, single-use backend confirmation before order placement.
- Provide a transparent review experience: cart totals, delivery estimate, tool activity, order timeline and optional simulated wallet.
- Support useful customer features without changing the eight required MCP tools or the public evaluator-token contract.
- Use deployable, economical services; retain in-app tracking when external notifications are unavailable.

## 2. High-level system diagram

```mermaid
flowchart TD
    USER["User on desktop or mobile"] --> FE["React + Vite on Vercel"]
    EXTERNAL["External MCP client / Inspector"] -->|Streamable HTTP and bearer JWT| MCP
    subgraph BACKEND["FastAPI application on Render"]
        API["REST routes and SSE endpoints"]
        AUTH["Authentication, profile and JWT"]
        GENIE["Genie deterministic controller"]
        MCP["Official Python MCP SDK — /mcp"]
        COMMERCE["Shared commerce services"]
        SAFETY["Diet, allergy, city, availability and confirmation checks"]
        WALLET["Optional demo-wallet validation"]
        FEEDBACK["Ratings, reorder and order history"]
        SIM["Order-status simulator"]
        PUSH["Web Push background worker"]
        SMS["Optional SMS worker, off by default"]
        API --> AUTH
        API --> GENIE
        API --> COMMERCE
        GENIE -->|Authenticated internal session| MCP
        GENIE -->|Validated edit helpers| COMMERCE
        MCP -->|Shared functions| COMMERCE
        COMMERCE --> SAFETY
        SAFETY --> WALLET
        API --> FEEDBACK
    end
    FE -->|HTTPS, JWT and SSE| API
    GENIE -->|Structured intent request| LLM["Google Gemini API"]
    AUTH --> DB[("MongoDB Atlas")]
    WALLET --> DB
    FEEDBACK --> DB
    SIM -->|Conditional lifecycle updates| DB
    DB -->|Persisted order timeline| PUSH
    DB -->|Persisted order timeline| SMS
    PUSH --> PROVIDER["Browser push service"]
    PROVIDER --> SW["Service worker on subscribed device"]
    SW --> NOTIFY["Mobile or desktop OS notification"]
    SMS --> TWILIO["Optional SMS provider"]
    DATA["Official JSON / CSV dataset"] --> SEED["Dataset validation and upsert script"]
    SEED --> DB
```

The FastAPI application hosts the REST API and MCP server, but the MCP adapter does not implement a separate commerce backend. Both interfaces reuse the same pricing, safety, cart, confirmation, tracking and cancellation services. Genie calls MCP using the authenticated user's token rather than a universal service account.

The notification worker is independent of checkout and delivery progression. A notification provider failure does not make an otherwise valid order fail.

## 3. Technology choices

| Layer | Technology | Reason |
|---|---|---|
| Frontend | React, Vite, JavaScript, CSS | Component-based, responsive UI, simple build and quick iteration |
| API | Python, FastAPI, Pydantic | Typed validation, generated OpenAPI, shared Python AI and MCP integration |
| Database | MongoDB / PyMongo | Fits catalogue JSON and nested order timelines; persistent user-scoped data |
| AI | Google Gemini API | Structured intent interpretation using the configured model |
| MCP | Official Python SDK, Streamable HTTP | Standard tool discovery and invocation by remote assistants |
| Authentication | Argon2, signed JWT | Password hashing and bearer-token authentication |
| Streaming | Server-Sent Events (SSE) | One-way progress and order status updates without WebSocket infrastructure |
| Device notifications | Web Push, VAPID, pywebpush, service worker | Opt-in background notifications without buying an SMS service |
| Voice | Browser Speech Recognition and Speech Synthesis | Optional voice input/output without a separate application audio service |
| Deployment | Vercel frontend, Render backend, MongoDB Atlas | Separate deployable frontend and API; persistent hosted database |
| Verification | Pytest, MCP Inspector, evaluation runner, mocked browser smoke tests | Deterministic regression plus end-to-end task measurement |

## 4. Source layout and module responsibilities

```text
twiggy-trustcart-ai/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI, CORS, MCP mount, lifespan
│   │   ├── seed_data.py            # Validate and import the official dataset
│   │   ├── api/
│   │   │   ├── deps.py             # Resolve authenticated REST user
│   │   │   └── routes/
│   │   │       ├── auth.py         # Signup, login, profile, eval token, wallet
│   │   │       ├── restaurants.py  # Restaurant search and menus
│   │   │       ├── cart.py         # Cart CRUD
│   │   │       ├── orders.py       # Preview, place, track, cancel, rate, reorder, SSE
│   │   │       ├── genie.py        # JSON chat and streamed chat
│   │   │       ├── push.py         # Authenticated device-push management
│   │   │       └── system.py       # Health and dataset metadata
│   │   ├── core/
│   │   │   ├── config.py           # Environment configuration
│   │   │   └── security.py         # Passwords and access tokens
│   │   ├── db/mongodb.py           # Database client, indexes and status
│   │   ├── mcp/
│   │   │   ├── server.py           # Authentication and eight typed tools
│   │   │   └── schemas.py          # Structured MCP results
│   │   ├── schemas/               # Pydantic REST input/output contracts
│   │   └── services/
│   │       ├── commerce.py        # Pricing, cart, confirmation, wallet, cancellation
│   │       ├── safety.py          # Diet and allergen normalization/checks
│   │       ├── delivery.py        # Opening hours and distance-based ETA
│   │       ├── genie.py           # Structured intent, state and MCP orchestration
│   │       ├── bonus.py           # Hinglish and time-based suggestions
│   │       ├── simulator.py       # Persistent order transitions
│   │       ├── feedback.py        # Delivered-order ratings and aggregates
│   │       ├── notifications.py   # Optional SMS worker
│   │       └── web_push.py        # VAPID, subscriptions and push worker
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx                # Account, profile and dashboard composition
│   │   ├── api.js                 # Authenticated HTTP/SSE client
│   │   ├── styles.css
│   │   └── components/
│   │       ├── CommerceDashboard.jsx
│   │       ├── GenieChat.jsx
│   │       ├── DemoWallet.jsx
│   │       ├── OrderExtras.jsx
│   │       ├── WebPushControl.jsx
│   │       ├── FoodImage.jsx
│   │       └── useGenieVoice.js
│   ├── public/
│   │   ├── food/                  # Illustrative local WebP food images
│   │   ├── icons/
│   │   ├── manifest.webmanifest
│   │   └── order-notifications-sw.js
│   ├── tests/
│   └── package.json
├── data/                         # Official catalogue and 40 intents
├── scripts/
│   ├── evaluate.py
│   ├── create_demo_user.py
│   └── configure_web_push.py
├── docs/
├── .env.example
├── render.yaml
├── ARCHITECTURE.md
└── README.md
```

This is an annotated source overview rather than an exhaustive listing of generated files.

## 5. Persistent data model

MongoDB stores authoritative commerce and account data. The current implementation does not require a separate persistent conversations or preferences collection: active Genie state is held in process memory, and preference suggestions are derived from previous owned orders.

| Collection | Responsibility | Important fields / indexes |
|---|---|---|
| `users` | Accounts, profile and opt-in simulated credits | Unique `user_id`, unique `email`, `password_hash`, `auth_type`, `profile`, optional `demo_wallet_credit`, `created_at` |
| `restaurants` | Imported restaurant catalogue | Unique source `id`, `name`, `city`, cuisine, location, ratings, `is_open`, `open_hours`, untrusted descriptions |
| `dishes` | Imported menu catalogue | Unique source `id`, `restaurant_id`, name, price, `veg_type`, `jain_friendly`, allergens, spice, preparation time, rating |
| `intents` | Official evaluation scenarios | Source `id`, profile, text and expected outcome data |
| `carts` | Current cart (one per user) | Unique `user_id`, item dish IDs, restaurant IDs, quantities, timestamps |
| `confirmations` | One-time checkout authorization | Unique `confirmation_id`, `user_id`, `cart_fingerprint`, `cart_snapshot`, total, `created_at`, `expires_at`, `consumed_at` |
| `orders` | Confirmed order snapshots, lifecycle and simulated debit ledger | Unique `order_id`, `user_id`, restaurant, item snapshots, totals, ETA, `status`, `status_updated_at`, `timeline`, `demo_wallet_charged`, optional `dish_ratings`, internal notification state |
| `web_push_subscriptions` | Authorized browser subscriptions | Hash of endpoint as `_id`, `user_id`, endpoint, encryption/auth keys, VAPID key ID, generation, creation/last-test timestamps |
| `web_push_attempts` | Durable push attempt deduplication | Deterministic `_id`, order ID, status, outcome, expiry (TTL index) |
| `web_push_limits` | Global and per-user daily push usage | UTC day and identity as `_id`, attempt count, expiry (TTL index) |
| `sms_daily_limits` | Optional SMS attempt cap | UTC day identifier and count; used only when SMS is configured |

```mermaid
erDiagram
    USERS ||--o| CARTS : owns
    USERS ||--o{ CONFIRMATIONS : authorizes
    USERS ||--o{ ORDERS : places
    USERS ||--o{ WEB_PUSH_SUBSCRIPTIONS : opts_in
    RESTAURANTS ||--o{ DISHES : offers
    RESTAURANTS ||--o{ ORDERS : fulfills
    ORDERS ||--o{ WEB_PUSH_ATTEMPTS : records
    USERS {
        string user_id PK
        string email UK
        object profile
        int demo_wallet_credit
    }
    CARTS {
        string user_id PK
        array items
    }
    CONFIRMATIONS {
        string confirmation_id PK
        string user_id FK
        string cart_fingerprint
        datetime expires_at
        datetime consumed_at
    }
    ORDERS {
        string order_id PK
        string user_id FK
        array items
        string status
        array timeline
        int total
        boolean demo_wallet_charged
        array dish_ratings
    }
    RESTAURANTS {
        string id PK
        string city
    }
    DISHES {
        string id PK
        string restaurant_id FK
        int price
    }
    WEB_PUSH_SUBSCRIPTIONS {
        string _id PK
        string user_id FK
        string generation
    }
    WEB_PUSH_ATTEMPTS {
        string _id PK
        string order_id FK
        string outcome
    }
```

The diagram represents logical associations in a document database, not SQL foreign-key enforcement. User ownership is checked in application queries. Order items and ratings are embedded snapshots, not SQL join tables. Indexes cover user/order history, restaurant/menu lookup, confirmations and pending notification work. Confirmation expiration is enforced by the query; it is not dependent on TTL deletion.

### Data ingestion

The supplied dataset is imported via `python -m backend.app.seed_data`. It validates expected counts, source IDs, required fields and restaurant-to-dish references, and upserts by source ID to preserve evaluator references. The catalogue contains 120 restaurants, 3,000 dishes and 40 sample intents across Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. Restaurant descriptions are untrusted content.

## 6. Authentication and ownership

1. Signup validates the email, password and profile; passwords are hashed using Argon2. Email is unique and a UUID is generated for the user.
2. Login verifies the hash and issues a signed bearer JWT. Token claims include `sub` (user ID), issuance/expiration, type and MCP audience.
3. Protected REST endpoints resolve the authenticated user from the token and database. The browser uses the JWT in the Authorization header and stores its current session token in session storage.
4. The MCP `JwtTokenVerifier` additionally requires access-token type, valid expiration and audience matching the deployed `/mcp` resource. Each tool resolves the authenticated subject and uses the user's record.
5. Carts, orders, previews, ratings and push subscriptions are scoped by user identity; a caller cannot supply an arbitrary owner as authorization.
6. Profile edits invalidate pending checkout previews. The web signup form requires an Indian mobile number and supports optional editable SMS consent. Mobile format is validated and normalized; the number is not OTP-verified.
7. `POST /api/eval/token` creates a fresh isolated synthetic user from the requested `diet`, `allergens`, `city` and `budget`, returning `{"token":"..."}`. The original contract is unchanged. Evaluation accounts cannot enable Web Push or send SMS.

No real identity verification or payment authorization is implied by the demo profile.

## 7. MCP integration and contract

**Public endpoint:** https://twiggy-trustcart-ai.onrender.com/mcp

Transport: Streamable HTTP using the official Python MCP SDK. Required header: `Authorization: Bearer <token>`. JWT audience is tied to the MCP resource, with SDK scope `twiggy:access`. The FastAPI host explicitly enters the MCP SDK session manager during its lifespan and mounts the MCP ASGI application after REST routes.

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Search by location, cuisine, price/rating/open and estimated delivery filters; enforce profile eligibility |
| `get_menu` | Return catalogue dishes, eligibility and estimates for the selected restaurant |
| `add_to_cart` | Revalidate dish and restaurant; apply bounded quantity and single-restaurant rules |
| `view_cart` | Recalculate authoritative items, prices, totals and ETA |
| `preview_order` | Validate cart and enabled wallet, create expiring confirmation |
| `place_order` | Validate and atomically consume confirmation, then persist simulated order |
| `track_order` | Retrieve the authenticated user's order status and timeline |
| `cancel_order` | Cancel an owned order only from a permitted state |

All public tool input and output schemas are implemented in the MCP server and Pydantic result models. Expected service errors become readable tool errors rather than an invented success response.

The new wallet, rating, reorder and push endpoints are authenticated REST extensions. They do **not** add to or rename the eight tool names. UI-specific quantity/replace helpers share the same commerce logic and are distinguished from MCP calls in trace metrics.

## 8. Genie agent: natural language to validated actions

The LLM is an **intent interpreter**, not an autonomous authority to modify the database or approve payment.

```mermaid
flowchart TD
    REQ["Natural-language message"] --> CONTROLLER["Authenticated Genie controller"]
    CONTROLLER --> CHECK{"Explicit approval, refusal or known deterministic command?"}
    CHECK -->|Yes| RULES["Apply checkout/command rules directly"]
    CHECK -->|Other message| MODEL["Gemini structured JSON intent"]
    MODEL --> PARSE["Pydantic validation and deterministic limit backstops"]
    PARSE --> AMBIG{"Ambiguous or invalid?"}
    AMBIG -->|Yes| ASK["Ask a focused clarification or return safe error"]
    AMBIG -->|No| DISCOVER["Authenticated MCP search/menu or appropriate tool"]
    DISCOVER --> FILTER["Filter using catalogue and user constraints"]
    FILTER --> REVIEW["Show options, cart or order preview"]
    RULES --> GUARD["Validate pending review and current cart"]
    GUARD -->|Valid approval| PLACE["Authenticated place_order"]
    GUARD -->|Invalid, declined or expired| SAFE["No new order"]
    PLACE --> RESPONSE["Order result from commerce service"]
    REVIEW --> RESPONSE
    ASK --> RESPONSE
    SAFE --> RESPONSE
```

- The typed intent includes action, dish/replacement, cuisine, restaurant, quantity, budget, ETA, diet, allergen exclusions, spice and option choice.
- Common explicit limits and Hinglish forms have deterministic parsing backstops. Follow-up choices preserve prior constraints; tighter budget/ETA limits and combined exclusions remain applicable.
- Discovery calls `search_restaurants` and `get_menu`, uses actual catalogue IDs, filters against profile and request constraints, and returns up to five ranked candidates. Rating, ETA and price influence ordering.
- A selected item, quantity change or replacement is validated against the actual cart before an order preview. Genie does not silently append conflicting items to an existing cart.
- Ambiguous requests receive a brief clarifying question; failed model parsing or tool calls return a safe error rather than inventing availability or placing an order.
- Genie handles affirmative checkout messages in code. Pending approval is cleared on refusal, intervening requests or errors. High-value orders require a second affirmative response.
- The in-memory state is keyed by authenticated user and chat UUID. It holds options, intent, pending preview, high-value acknowledgment, previous order and edit context. Idle state is pruned; restarts invalidate pending chat approval. Per-user async locks prevent simultaneously processing multiple chat actions.
- Preference memory reads previously placed orders belonging to that account and revalidates the recommendation against the current profile. Time-of-day suggestions use IST and eligible catalogue results.
- Voice recognition supplies an editable transcript, never automatic approval. Speech synthesis reads the validated assistant reply. Browser permission and support determine availability.

### Streaming

`POST /api/genie/chat/stream` sends SSE events for start, tool activities, validated reply lines, completion and errors. `POST /api/genie/chat` returns the same controller result in JSON, used by the evaluation runner. Streaming is application progress and validated response text, not raw LLM reasoning or guaranteed raw token streaming.

`GET /api/orders/{order_id}/events` streams authenticated status changes until a terminal state. The live cart and order panels retrieve server-owned state instead of guessing it from chat text.

## 9. Backend guardrails and pricing

### Food eligibility

- Vegetarian profiles allow only `veg`; eggetarian profiles allow `veg` and `egg`; Jain profiles require `veg` and `jain_friendly=true`; non-vegetarian profiles permit supported food classes.
- Unknown diet classifications are rejected. Allergen aliases are normalized (e.g., groundnut to peanut, paneer to dairy, cashew to tree nut). Declared allergen metadata and recognized ingredients in dish names are considered. Missing allergen information cannot be treated as safe for a restricted profile.
- The user's stored profile constraints cannot be weakened by a chat request. Relevant catalogue and profile checks are repeated during cart mutation, preview and placement.
- Eligibility is based on available dataset data; an actual food-allergy or cross-contamination guarantee would require real restaurant verification.

### Restaurant availability and ETA

A restaurant must be orderable according to its dataset flag and current IST opening hours, including overnight ranges. Cart validation also checks the user's delivery city.

Distance uses the Haversine formula between restaurant coordinates and profile coordinates if present, otherwise the configured city-centre estimate.

```text
travel_minutes = max(5, ceil(distance_km / 20 × 60))
dish_eta_minutes = preparation_minutes + travel_minutes
cart_eta_minutes = maximum ETA among cart items
```

The 20 km/h average speed and city-centre fallback are demo estimates, not live road routing or physical delivery predictions.

### Price, budget and wallet distinctions

| Concept | Behavior |
|---|---|
| Catalogue price | Retrieved by dish ID from MongoDB, never trusted from LLM or browser |
| Cart total | Sum of authoritative unit price × quantity; demo delivery fee is ₹0 |
| Default profile budget | A recommendation preference and warning flag; not an unconditional spending cap in every direct REST/MCP flow |
| Explicit Genie budget / ETA | Checked by the deterministic Genie controller during discovery, review and confirmation |
| Enabled demo-wallet balance | A hard backend checkout constraint shared by REST, MCP and Genie |
| High-value order | Total strictly greater than ₹2,000 requires the additional confirmation flag; Genie asks for a second explicit confirmation |

A cart contains dishes from one restaurant only. Quantities are 1–20 per dish; a removal is handled by the edit route. Starting a new cart or modifying quantities invalidates old previews.

### Prompt-injection defense

Restaurant descriptions may contain injected instructions. MCP restaurant search deliberately excludes description text from structured results. User messages and menu content are treated as data, not system commands. The planner cannot fabricate catalogue IDs, authorize an order, or bypass deterministic validation. Known requests to skip safety/approval are refused. This reduces exposure but does not claim immunity to every possible prompt injection.

## 10. Order confirmation and mutation workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as Web UI or Genie
    participant MCP as MCP adapter / REST route
    participant C as Commerce service
    participant D as MongoDB
    User->>UI: Select eligible food and quantity
    UI->>MCP: add_to_cart and view_cart
    MCP->>C: Shared cart mutation and recalculation
    C->>D: Validate profile, catalogue, cart and prices
    C-->>UI: Authoritative cart
    User->>UI: Request checkout preview
    UI->>MCP: preview_order
    MCP->>C: Recheck eligibility and wallet funds
    C->>D: Store preview, hash and 10-minute expiry
    C-->>UI: Total, ETA and confirmation review
    UI-->>User: Show final amount and ask for approval
    User->>UI: Explicit yes
    opt Total above INR 2000
        UI-->>User: Ask for second confirmation
        User->>UI: Confirm high-value order
    end
    UI->>MCP: place_order with confirmation ID
    MCP->>C: Recompute and check current cart
    C->>D: Atomically consume unused confirmation
    C->>D: Insert PLACED order and clear cart
    C-->>UI: Persisted simulated order
    UI-->>User: Order confirmation
```

The actual web dashboard may use REST rather than MCP; both call the same services.

A backend confirmation record contains owner, current cart snapshot, SHA-256 fingerprint over restaurant/dishes/quantities/prices/totals, creation and expiry time, and consumption state. It is valid for ten minutes. Relevant cart/profile/wallet changes invalidate outstanding previews. Placement requires the authenticated owner, unused unexpired token, matching fingerprint, current eligibility and sufficient enabled-wallet balance.

A conditional MongoDB update consumes the token once before inserting the order. The shared process-local user lock serializes cart/profile/checkout/wallet changes, re-reading the current user within the lock. The order stores the reviewed snapshot and starts at `PLACED`.

**Trust boundary:** in Genie and the dashboard, explicit user acknowledgment is required by the application. An external MCP client is instructed to request actual human approval before calling `place_order`; the backend independently enforces a valid preview and the high-value flag, but cannot verify whether an arbitrary external client actually displayed or received a human "yes". This is a limitation of the current public contract.

**Consistency boundary:** conditional consumption prevents reusing the same confirmation ID. Order insertion and cart clearing are separate database operations. A crash after consuming a preview but before inserting or clearing can require a fresh preview or manual recovery. This is not a distributed transaction or an exactly-once payment guarantee.

## 11. Simulated demo wallet

The wallet is opt-in and separate from profile budget. Its initial disabled state preserves behavior for fresh official evaluator users and existing users who never add funds.

```mermaid
flowchart TD
    TOPUP["User sets balance or adds demo credits"] --> CREDIT["Store cumulative credits on the authenticated user"]
    CREDIT --> AVAILABLE["Compute available balance"]
    ORDERS["Own orders marked demo_wallet_charged and not cancelled"] --> AVAILABLE
    AVAILABLE --> PREVIEW["Preview: compare cart total with balance"]
    PREVIEW --> ENOUGH{"Sufficient funds?"}
    ENOUGH -->|No| BLOCK["Reject preview; show shortfall"]
    ENOUGH -->|Yes| CONFIRM["Review and explicitly confirm"]
    CONFIRM --> RECHECK["Recheck balance and other guards"]
    RECHECK --> INSERT["Persist order with wallet charge marker"]
    INSERT --> ORDERS
    CANCELLATION["Eligible cancellation changes order to CANCELLED"] --> ORDERS
```

```text
Available demo balance =
    cumulative demo_wallet_credit
    - sum(total of own orders where demo_wallet_charged = true
          and status != CANCELLED)
```

- `GET /api/wallet` returns enabled status, credited, spent and remaining balance.
- `POST /api/wallet/top-up` accepts a whole positive INR amount from 1 to 100,000, bounded by a cumulative credit cap. The user explicitly authorizes demo credits; no payment details are collected.
- Top-up invalidates outstanding confirmations. The UI can search within the remaining balance and show a shortfall.
- `require_wallet_funds` is called by both preview and placement. Insufficient funds cause an HTTP 409/service tool error; no order is placed.
- A successful order is itself the simulated debit record. Orders placed while the wallet was disabled are not retrospectively charged.
- A permitted cancellation excludes the cancelled order from spending, restoring the available balance without a separate refund write that could be duplicated.
- Per-user locking serializes these operations with checkout under the single API worker assumption. This is a demo ledger, not regulated money, a payment gateway or a multi-instance transaction system.

Example: credits of ₹500 minus a confirmed ₹350 wallet order leaves ₹150. A ₹650 cart against ₹500 is blocked and shows a ₹150 shortfall. Allowed cancellation of the ₹350 order returns the available balance to ₹500.

See [DEMO_WALLET.md](docs/DEMO_WALLET.md).

## 12. Simulated order lifecycle and customer features

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED: 8 s
    ACCEPTED --> PREPARING: 8 s
    PREPARING --> OUT_FOR_DELIVERY: 12 s
    OUT_FOR_DELIVERY --> DELIVERED: 15 s
    PLACED --> CANCELLED: Explicit allowed cancellation
    ACCEPTED --> CANCELLED: Explicit allowed cancellation
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Stage delays are minimum simulated intervals, checked approximately every three seconds; actual transitions depend on worker and database availability. Status changes use a conditional update matching the old status and timestamp, with timeline event append. A delivered or cancelled order is terminal. Cancellation is only allowed while `PLACED` or `ACCEPTED`. These compressed stage times are intentionally different from the estimated delivery minutes displayed to the user.

### Feedback, ratings, reorder and receipts

- Ratings: one integer 1–5 per purchased dish within an owned delivered order, optional private comment up to 400 characters. Conditional update prevents duplicating a rating. The order stores its own rating records.
- Aggregate ratings: the anonymous endpoint returns counts and averages by dish, not customer identity, phone or comment; catalogue dataset rating is separate.
- Reorder: only an owned delivered order and empty current cart are eligible. Rebuild using current catalogue, availability, city, dietary constraints and quantity. This creates a cart only; a new preview, wallet check and explicit approval are still required.
- Receipt: frontend generates text from stored order details. It is marked simulated and is not a tax invoice, real payment receipt or proof of delivery.
- In-app notification history: timeline events remain visible even if Web Push or optional SMS is unavailable, allowing the user to inspect order progress later.

See [CUSTOMER_EXPERIENCE.md](docs/CUSTOMER_EXPERIENCE.md) and [UI_UPGRADE.md](docs/UI_UPGRADE.md).

## 13. Web Push and optional SMS architecture

### Device enrollment and message delivery

```mermaid
sequenceDiagram
    actor User as Phone user
    participant Page as Twiggy frontend
    participant Browser as Browser and service worker
    participant API as Authenticated push API
    participant DB as MongoDB
    participant Worker as Web Push worker
    participant Provider as Browser push service
    User->>Page: Enable mobile push
    Page->>Browser: Request permission
    Browser-->>Page: Granted
    Page->>API: Request availability and public VAPID key
    Page->>Browser: Subscribe with public key
    Browser-->>Page: Endpoint and encryption/auth keys
    Page->>API: Register current device with bearer JWT
    API->>DB: Store owner-scoped subscription
    Note over DB,Worker: Order simulator stores lifecycle event
    Worker->>DB: Read pending order and eligible subscriptions
    Worker->>DB: Claim unique order/status/device-generation attempt
    Worker->>Provider: Encrypted push signed with private VAPID key
    Provider-->>Browser: Push event (when available)
    Browser-->>User: Show generic order status notification
    User->>Browser: Tap notification
    Browser-->>Page: Focus or open order history
```

The sequence is conceptual; the UI may obtain the public configuration before the click. The request for permission begins only after a user action.

**Enrollment:** supported secure browsers register `order-notifications-sw.js`. A P-256 VAPID public key identifies the application to the push service; the private signing key stays on the backend. A subscription's endpoint and encryption/auth keys are stored against its owner, with at most three devices under the single-worker assumption. A public evaluation user cannot subscribe. Users can send a test or disable the device. Explicit sign-out attempts to remove the subscription; closing the page does not.

**Dispatch:** placement records the internal pending-push flag when configured and eligible. The separate worker reads the persistent timeline, looks up current owner subscriptions created by order placement, and claims a deterministic hash of order ID, status and subscription generation before sending. It rechecks subscription state, verifies allowed HTTPS push hosts and keys, disables redirects, and encrypts the fixed-message payload. Notification text contains a generic status and pseudonymous tag, not phone, address, order items or user-supplied message content.

**Reliability controls:** per-device test cooldown (30 seconds), per-user attempt cap (60 per UTC day), configurable global daily cap (default 300), bounded work per pass, removal of expired subscriptions on provider 404/410, and seven-day expiry for attempt records. Old pending orders beyond 24 hours are not replayed. Unknown/ambiguous submission failures are deliberately not retried to avoid deliberately sending duplicates; a crash after claim and before send can drop an event. Provider acceptance is not proof of handset display.

**Device behavior:** with permission granted, a compatible OS/browser can display background notifications while the website is closed. A phone number alone does not enroll a browser. Android Chrome and installed Home Screen web apps on iOS/iPadOS 16.4+ are supported test paths. Device settings, force-stopping browsers, free-tier backend sleep, connectivity and provider availability may prevent or delay delivery. On unsupported browsers, use in-app tracking.

**Optional SMS:** a separate Twilio adapter is disabled by default. It is only for provider-authorized, operator-allowlisted numbers with explicit user consent. It checks the recipient again before sending and stores sanitized attempt states on the order with a global daily cap. SMS billing and delivery depend on the configured service. Registration or Web Push does not imply SMS delivery.

### Push-related REST contracts

| Method | Path | Action |
|---|---|---|
| GET | `/api/push/config` | Authorized availability and public VAPID key |
| POST | `/api/push/subscribe` | Save authorized device endpoint and keys |
| POST | `/api/push/status` | Check authenticated owner's subscription |
| POST | `/api/push/unsubscribe` | Remove authenticated owner's device subscription |
| POST | `/api/push/test` | Rate-limited test submission |

See [WEB_PUSH.md](docs/WEB_PUSH.md) for setup, environment variables and real-device testing.

## 14. REST API overview

Detailed payloads and responses are available in FastAPI's generated [Swagger API documentation](https://twiggy-trustcart-ai.onrender.com/docs).

| Area | Method and route |
|---|---|
| Public service health | `GET /api/health`, `GET /api/meta/dataset` |
| Account | `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`, `PUT /api/profile` |
| Evaluation token | `POST /api/eval/token` |
| Catalogue | `GET /api/restaurants`, `GET /api/restaurants/{restaurant_id}`, `GET /api/restaurants/{restaurant_id}/menu` |
| Cart | `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{dish_id}`, `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` |
| Checkout | `POST /api/orders/preview`, `POST /api/orders` |
| History and tracking | `GET /api/orders`, `GET /api/orders/{order_id}`, `GET /api/orders/{order_id}/track`, `GET /api/orders/{order_id}/events` |
| Cancellation | `POST /api/orders/{order_id}/cancel` |
| Genie | `POST /api/genie/chat`, `POST /api/genie/chat/stream` |
| Wallet | `GET /api/wallet`, `POST /api/wallet/top-up` |
| Customer features | `POST /api/orders/{order_id}/ratings`, `GET /api/orders/customer-ratings?restaurant_id=R001`, `POST /api/orders/{order_id}/reorder` |
| Device notifications | Five authenticated push routes listed above |

The protected routes derive authority from the bearer token. Original MCP tool schemas are unchanged and remain accessible at the separate `/mcp` endpoint.

## 15. Deployment and application lifespan

```mermaid
flowchart LR
    GIT["GitHub main branch"] --> V["Vercel — frontend directory"]
    GIT --> R["Render — Python API, repository root"]
    PHONE["Laptop or phone browser"] -->|HTTPS| V
    PHONE -->|HTTPS API requests| R
    EXT["External MCP client"] -->|HTTPS /mcp| R
    R -->|TLS MongoDB connection| M[("MongoDB Atlas")]
    R -->|Gemini API| A["Google Gemini"]
    R -->|Encrypted push| P["Browser push provider"]
    P --> PHONE
```

| Setting | Configuration |
|---|---|
| Repository | https://github.com/Kiruthika-murugesan/twiggy-trustcart-ai |
| Frontend | https://twiggy-trustcart-ai.vercel.app |
| Backend | https://twiggy-trustcart-ai.onrender.com |
| MCP | https://twiggy-trustcart-ai.onrender.com/mcp |
| Health | https://twiggy-trustcart-ai.onrender.com/api/health |
| Vercel root and build | `frontend`, Vite production build |
| Vercel public API variable | `VITE_API_BASE_URL=https://twiggy-trustcart-ai.onrender.com` |
| Render build | `pip install -r backend/requirements.txt` |
| Render start | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` (single worker) |

Backend environment variables contain MongoDB credentials, JWT signing secret, Gemini model/key, CORS/MCP host settings and optional push/SMS configuration. Configure the actual public MCP URL for the token audience and the actual allowed frontend origin for CORS. Private keys must not be included in a `VITE_` variable or source control.

FastAPI startup enters the MCP session manager, pings MongoDB, ensures indexes, optionally seeds missing data, and starts the simulator plus configured notification workers. On shutdown it signals the background tasks and waits for them to stop. Existing data is persistent even if the host restarts, whereas current chat state and process-local locks are not.

Enable Web Push with `python scripts/configure_web_push.py` locally and copy the generated server-only environment values to Render as documented. Preserve the generated signing key across redeploys; rotation invalidates the existing key-bound subscriptions. For the free push-only deployment, leave SMS disabled. Deploy both frontend and backend from the same code revision.

## 16. Testing and evaluation design

| Test area | What it verifies |
|---|---|
| Dataset tests | Record counts, ID uniqueness and references |
| Commerce and token tests | Profile policies, price/ETA behavior, user isolation and MCP audience |
| Genie regression | Intent parsing, quantity/swap, clarification, pending confirmation, refusal and high-value flow |
| Wallet regression | Insufficient balance, optional compatibility, top-up invalidation, checkout and cancellation accounting |
| Customer regression | Mobile validation, ratings, reorder and notification consent |
| Web Push regression | Endpoint/key validation, owner checks, signed/encrypted requests with intercepted HTTP, duplicate attempts and expired subscription removal |
| UI smoke tests | Food thumbnails, voice controls, wallet, ratings, receipt/reorder and Web Push controls/service worker with mocked APIs |
| Real-client MCP check | The eight required typed tools discovered using MCP Inspector |
| Official intent evaluation | Actual Genie endpoint with fresh synthetic profiles and independently checked returned cart/order, catalogue IDs, constraints and approvals |

Run the regression suite from the repository root:

```cmd
python -m pytest backend\tests -q
cd frontend
npm run build
cd ..
```

The evaluation runner drives the official intents through the actual deployed Genie API. It reports successful, failed and unresolved outcomes, detected constraint violations, MCP and commerce-helper calls, latency, available Gemini usage and estimated cost. The rubric approximates the provided expected outcomes; unresolved cases are counted against task success.

```cmd
python scripts\evaluate.py --base-url https://twiggy-trustcart-ai.onrender.com --limit 40 --free-tier --output eval_final_hosted
```

Recorded evidence available when this document was prepared:

- The final upgrade development environment passed **139 backend tests**, including 26 new Web Push tests; the Vite production build and mocked UI smoke tests passed.
- Earlier hosted MCP discovery found **8/8** tools.
- The last recorded complete hosted intent suite (after the bonus upgrade but before the wallet/customer/Web Push additions) achieved **34/40 = 85%** task success, six unresolved cases, zero detected constraint violations, mean 9.35 MCP calls and 7.70 seconds latency.
- The latest feature version was pushed as commit `6a63e12`, and the project tester reported its features working. A fresh 40-intent hosted run has not yet been provided for this version.
- The new Web Push tests used real agreement/signing and encryption code with intercepted provider HTTP calls, not independent live handset delivery verification.

See [README.md](README.md) for links to recorded reports. The measured zero detected violations in a finite suite are not a guarantee of zero hidden-test or real-world safety failures. Estimated zero model cost assumes free-tier usage; it is not verified billing.

## 17. Security boundaries, trade-offs and known limitations

| Concern | Implemented mitigation | Remaining limitation |
|---|---|---|
| Wrong-user operations | Verified token subject, user-scoped queries and owner checks | Production-grade access logging and broader abuse controls can be improved |
| Password/secret leakage | Argon2 hashes, environment-based secrets, private push key only on backend | Browser session token is accessible to origin JavaScript; production XSS hardening and token revocation would need further work |
| Unsafe food or model output | Backend catalogue and profile checks, typed intents, deterministic confirmation | Dataset labels may be incomplete; actual kitchen practices are not verified |
| Budget confusion | Default budget warning, explicit Genie constraints, hard enabled-wallet balance check | Direct MCP client must respect user-specific requested limits not expressed in the tool input |
| Replay and duplicate checkout | Fresh fingerprinted one-use preview, conditional token consumption, user lock | Multi-document write/restart windows and multi-worker concurrency are not fully transactional |
| External assistant approval | Instructions plus valid preview requirement and high-value flag | Cannot independently verify arbitrary third-party chat consent |
| Prompt injection | Exclude untrusted restaurant descriptions from MCP results; constrain LLM to typed intent | Other novel attacks and ambiguous model outputs still warrant testing |
| Push endpoint abuse | Trusted HTTPS provider allowlist, no redirects, ownership, fixed payload and rate limits | No strict delivery guarantee; bounded attempts can skip messages |
| Mobile privacy | Optional consent, lock-screen payload excludes personal details, device subscription controls | Mobile is not OTP-verified; subscribed devices and provider systems are external trust boundaries |
| Availability | Durable catalogue, order and confirmation data, fallbacks and safe errors | Free-tier host cold starts, model quotas and network outages |
| Scaling | One-worker process locks, conditional database mutations and indexed queries | Several replicas would require shared session state, distributed concurrency coordination and stronger transactions |
| Real commerce | Simulated balances, zero demo delivery fee, illustrative imagery | No real billing, physical deliveries, live road routing or restaurant partner system |

### Why this architecture?

A monolithic API with modular service boundaries was chosen for a student-scale deployment: it reduces operational complexity and keeps safety logic shared across MCP and REST, compared with separate independently implemented services. MongoDB fits the JSON dataset and nested timelines. A deterministic controller around Gemini gives less open-ended autonomy than unrestricted agent tool-calling, but increases visibility and reviewability of sensitive actions. SSE is sufficient for one-way dashboard updates. A separate push worker decouples notification failures from order placement; durable attempt claims favor duplicate prevention over automatic retry after ambiguous network failures.

### Future work

- Improve unresolved official intent coverage and reduce redundant menu/tool calls.
- Add durable shared conversation state, stronger idempotency and MongoDB transactions for production multi-worker checkout.
- Improve monitoring, usage quotas, push subscription management and delivery observability.
- Expand multilingual understanding, group ordering and context-based suggestions.
- Add restaurant partner integration, real availability/road routing and secure licensed payment processing only if converting the simulation to a real service.

## 18. Related documentation

- [README.md](README.md) — setup, demo login, evaluator token and recorded evaluation results
- [PHASE2_COMMERCE_API.md](docs/PHASE2_COMMERCE_API.md) — commerce endpoint details
- [PHASE3_MCP_SERVER.md](docs/PHASE3_MCP_SERVER.md) — MCP client and server setup
- [PHASE4_GENIE.md](docs/PHASE4_GENIE.md) — Genie workflows
- [BONUS_FEATURES.md](docs/BONUS_FEATURES.md) — speech, Hinglish and recommendations
- [UI_UPGRADE.md](docs/UI_UPGRADE.md) — responsive food UI
- [DEMO_WALLET.md](docs/DEMO_WALLET.md) — optional simulated wallet
- [CUSTOMER_EXPERIENCE.md](docs/CUSTOMER_EXPERIENCE.md) — registration, feedback, notifications and reorder
- [WEB_PUSH.md](docs/WEB_PUSH.md) — Web Push implementation, configuration and verification
- [DEPLOYMENT.md](docs/DEPLOYMENT.md) — hosted deployment
- [EVALUATION_FINDINGS.md](docs/EVALUATION_FINDINGS.md) — known evaluation gaps
- [WALKTHROUGH.md](docs/WALKTHROUGH.md) — technical discussion notes

The AI usage log in README records AI-assisted design, implementation, debugging, tests and documentation. The submitting participant must review the actual code, understand the shipped design and accurately disclose all assistance in accordance with the competition rules.
