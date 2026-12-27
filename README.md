# Twiggy TrustCart AI

**India AI Open · Round 2 · AI Engineer Build**

Twiggy TrustCart AI is a safety-first, AI-powered food-ordering assistant that enables users to discover restaurants, select dishes, manage their cart, confirm orders and track simulated deliveries through natural-language conversations.

The application integrates a React frontend, FastAPI commerce backend, MongoDB database, authenticated Model Context Protocol (MCP) server and Google Gemini AI.

The latest upgrade includes an optional demo wallet, a colorful food-ordering interface, customer ratings and feedback, reorder and receipt features, mobile registration, and opt-in background Web Push notifications.

All orders and wallet transactions are simulated. No real payments or food deliveries are processed.

---

## Live Deployment

| Component | Link |
|---|---|
| Frontend | https://twiggy-trustcart-ai.vercel.app |
| Backend | https://twiggy-trustcart-ai.onrender.com |
| API Documentation | https://twiggy-trustcart-ai.onrender.com/docs |
| MCP Endpoint | https://twiggy-trustcart-ai.onrender.com/mcp |
| Health Check | https://twiggy-trustcart-ai.onrender.com/api/health |
| GitHub Repository | https://github.com/Kiruthika-murugesan/twiggy-trustcart-ai |

---

## Evaluator Demo Account

Use the following synthetic demo account to explore the deployed application:

- Email: `judge-demo@example.com`
- Password: `TwiggyDemo2026!`

Evaluators can also register a fresh account with their own dietary preferences, allergies and budget. The web signup form requires an Indian mobile number; authentication remains email/password based.

Use a separate synthetic account to test wallet top-ups, ratings and personal device notifications. Do not enable push on the shared demo account or change its balance/profile unless intentionally modifying the demo experience.

This is an intentionally public, synthetic demo account. It contains no real payment information or private identity data. Shared order history may be visible to other users of this demo account.

---

## Project Highlights

- 120 restaurants across 6 Indian cities
- 3,000 dishes from the official dataset
- 40 official evaluation intents
- 8 authenticated MCP tools
- 139 passing automated backend tests in the final upgrade development environment, including 26 Web Push tests
- 85% task success (34/40) in the last recorded full hosted evaluation, run before the wallet/customer/Web Push upgrade
- Zero detected constraint violations in that recorded evaluation
- Voice-enabled food ordering
- Hinglish food ordering
- Time-based food recommendations
- Preference memory from previous orders
- Streaming AI chat with visible tool activity
- Live cart and simulated delivery tracking
- User-entered simulated wallet balance, top-ups, insufficient-balance protection and eligible cancellation credit restoration
- Mobile registration and optional SMS consent
- Customer ratings for delivered dishes, private feedback, safe reorder and downloadable receipts
- Free opt-in background Web Push for order lifecycle events
- Colorful, responsive food discovery with locally bundled food images

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React.js, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Database | MongoDB Atlas |
| AI Model | Google Gemini |
| AI Integration | Gemini API with structured intent interpretation |
| MCP | Official Python MCP SDK |
| MCP Transport | Streamable HTTP |
| Authentication | JWT and Argon2 password hashing |
| Streaming | Server-Sent Events (SSE) |
| Voice Input | Browser Speech Recognition API |
| Voice Output | Browser Speech Synthesis API |
| Mobile Notifications | Web Push API, VAPID, pywebpush, service worker |
| Optional SMS | Twilio adapter (disabled by default) |
| Installable Web App | Web App Manifest and Home Screen icons |
| Testing | Pytest, MCP Inspector, custom evaluation runner |
| Frontend Deployment | Vercel |
| Backend Deployment | Render |
| Version Control | Git and GitHub |

---

## System Architecture

```mermaid
flowchart TD
    U[User on desktop or mobile] --> F[React and Vite frontend on Vercel]
    F --> A[FastAPI backend on Render]
    A --> AUTH[Authentication and user profile]
    A --> G[Genie AI agent]
    G --> L[Google Gemini API]
    G --> MCP[Authenticated MCP client]
    EXT[External MCP-capable assistant] --> S[MCP server]
    MCP --> S
    S --> C[Shared commerce services]
    A --> C
    C --> SAFETY[Diet, allergen, budget and confirmation guardrails]
    SAFETY --> W[Optional demo wallet balance validation]
    W --> DB[(MongoDB Atlas)]
    AUTH --> DB
    A --> R[Ratings, reorder and order history]
    R --> DB
    SIM[Order status simulator] --> DB
    A --> SSE[Server-Sent Events]
    SSE --> F
    F --> SUB[Authorized device push subscription]
    SUB --> A
    A --> DB
    DB --> P[Background Web Push worker]
    P --> PS[Browser push service]
    PS --> SW[Service worker]
    SW --> N[Mobile OS notification]
```

The AI model interprets the user's intent. The commerce backend independently validates dietary restrictions, allergens, budget constraints, cart state and order confirmation before performing sensitive actions.

Both Genie and external MCP clients use the same commerce tools. The optional wallet is validated by those shared commerce services, without adding or renaming MCP tools. Order state and wallet accounting are stored in MongoDB. The independent notification worker reads the durable order timeline; provider delays or notification failures do not block checkout or the simulator.

For a detailed architecture explanation, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Mandatory Requirements

| Requirement | Implementation | Status |
|---|---|---|
| M1 - Authentication and Profile | Signup, login, Argon2 password hashing, signed JWT, editable diet, allergens, address, mobile number, consent and budget, user-scoped carts and orders | Implemented |
| M2 - Commerce API | Restaurant discovery, menus, price and dietary filters, distance-based ETA, cart operations, closed-restaurant validation and simulated order lifecycle | Implemented |
| M3 - MCP Server | Eight typed tools, Streamable HTTP transport, per-user authentication and expiring one-use confirmation IDs | Verified using MCP Inspector |
| M4 - Genie Agent | Gemini-based intent interpretation, clarification, multi-turn quantity and dish replacement, cart review and explicit confirmation | Implemented |
| M5 - Guardrails | Backend diet and allergen validation, budget checks, confirmation invalidation, high-value confirmation and prompt-injection protection and opt-in wallet balance validation | Implemented and tested |
| M6 - Evaluation | Reproducible evaluation runner covering all 40 official sample intents | Completed |

Implementation status does not imply that every hidden evaluation case will pass.

---

## Additional Features

### G1 - Streaming Replies and Tool Activity

- Server-Sent Events for streaming responses and progress.
- Visible MCP tool-call activity.
- Readable results and validated responses.
- Live cart panel.

### G2 - Preference Memory

Users can request suggestions based on previous orders using phrases such as:

- "Show me my usual."
- "Suggest something I ordered before."

Previous preferences are revalidated against the current dietary profile, availability and applicable constraints.

### G3 - Live Order Tracking

Users can track their simulated orders directly through Genie.

The application supports authenticated SSE order-status updates and displays the order timeline.

---

## Bonus Features

### 1. Voice Ordering

Users can speak their food-ordering requests using the microphone button.

The browser-generated transcript is displayed for review and editing before it is submitted.

Speech recognition does not automatically send requests or approve orders.

### 2. Text-to-Speech Responses

Genie supports optional spoken responses through browser speech synthesis.

Users can:

- Enable or disable spoken replies.
- Read the latest assistant response aloud.
- Continue using the text interface if speech features are unsupported.

### 3. Hinglish Food Ordering

Genie supports mixed Hindi-English requests, including common Roman Hindi expressions relating to budget, dietary preferences, spice levels and delivery time.

Example requests:

- "300 rupees ke andar veg biryani dikhao."
- "30 minute ke andar dinner chahiye."
- "Mujhe spicy vegetarian food chahiye."

Hinglish requests use the same backend validation and MCP ordering workflow.

### 4. Time-Based Food Recommendations

The "Suggest food for now (IST)" feature recommends food according to the current Indian Standard Time and applicable user preferences.

Recommendations consider:

- Time of day
- Meal context
- User dietary profile
- Default budget
- Restaurant availability

Suggestions do not automatically place orders.

For details, see [Bonus Features](docs/BONUS_FEATURES.md).

---

## Customer Experience and UI Enhancements

### Colorful Food-Ordering Interface

- Responsive food discovery, restaurant and menu cards, cuisine filtering, and locally bundled WebP food images.
- Food thumbnails in cart, Genie recommendations and order history.
- Clear budget, dietary, allergy and confirmation cues.
- Visible live cart, tool-call trace, order timeline, notification panel and feedback controls.

Food imagery is illustrative; it does not represent an actual restaurant's meal.

See [UI Upgrade](docs/UI_UPGRADE.md).

### Demo Wallet

The optional wallet is separate from the profile's default food budget. It is disabled until a user explicitly enters or tops up a simulated amount.

- Set an initial balance and add simulated credits.
- Use the **Find food within balance** action for budget-aware discovery.
- Show the final order amount, remaining balance and any shortfall before checkout.
- Reject order preview and placement if the enabled wallet has insufficient funds.
- Deduct simulated spending only for a successfully placed order; restore eligible cancelled amounts through the order ledger.
- Retain explicit confirmation, diet and allergen checks, and additional confirmation above ₹2,000.

For example, a ₹500 wallet cannot place a ₹650 order; the user can reduce the cart or explicitly add demo credits. A successfully placed ₹350 order leaves ₹150. Previously placed orders are not charged retroactively. Top-ups invalidate existing previews.

Credits are stored on the user. The available balance is calculated from credits minus the totals of wallet-charged, non-cancelled orders. The existing per-user mutation lock serializes wallet and checkout changes under a single backend worker; this is not a production payment ledger.

See [Demo Wallet](docs/DEMO_WALLET.md).

### Mobile Registration and Notification History

- The web signup form asks for an Indian mobile number. Common ten-digit and +91 formats are normalized.
- SMS consent is optional and editable. The number is not OTP-verified; authentication is by email and password.
- Recent order activity includes placed, accepted, preparing, out for delivery, delivered and allowed cancellation events.
- The backend preserves compatibility with existing profiles and the original evaluator-token contract.

### Free Background Web Push Notifications

- Device-level opt-in with **Enable mobile push**, **Send test notification** and **Disable push** controls.
- On supported, permitted devices, order lifecycle events can appear in the operating system notification panel even when the website is closed.
- The browser receives encrypted messages through the Web Push API, VAPID and a service worker. Tapping a notification opens order history.
- The backend stores a subscription for the authenticated user's device, checks trusted HTTPS push endpoints, claims each order/status/device attempt once and removes expired subscriptions.
- The private VAPID signing key stays in the backend environment. Public evaluation users cannot enable push. Rate limits help control traffic.
- Closing the page keeps the subscription active; signing out attempts to disable push for that browser.
- In-app notifications are always the fallback. Web Push requires no paid SMS API, but availability and delivery depend on browser permissions, hosting and network conditions.

Real SMS is a separate optional Twilio integration, disabled by default. SMS delivery is not implied by mobile registration or free Web Push. Only operator-authorized, consented recipients may be used if SMS is explicitly configured.

See [Web Push setup](docs/WEB_PUSH.md) and [Customer Experience](docs/CUSTOMER_EXPERIENCE.md).

### Ratings, Reorder and Receipts

- A signed-in customer can rate a dish from their delivered simulated order on a 1-to-5 scale, with optional private feedback.
- Duplicate ratings, ratings for unpurchased dishes, and ratings on orders that have not been delivered are blocked.
- Anonymous customer rating aggregates are displayed separately from the dataset ratings.
- **Order again** reconstructs a cart from an eligible delivered order after rechecking current prices, availability, location and safety constraints. It does not place an order automatically.
- Download a simulated text receipt containing order items, prices, total and order ID. Receipts are not invoices or proof of payment.

### Additional REST Endpoints

These authenticated REST endpoints supplement the original MCP contract; the eight public MCP tool names and schemas remain unchanged.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/wallet` | Read own demo-wallet balance |
| POST | `/api/wallet/top-up` | Add positive simulated credits |
| POST | `/api/orders/{order_id}/ratings` | Rate a purchased dish after delivery |
| GET | `/api/orders/customer-ratings?restaurant_id=R001` | Read anonymous rating aggregates |
| POST | `/api/orders/{order_id}/reorder` | Rebuild an eligible cart without placing an order |
| GET | `/api/push/config` | Read push availability and public key |
| POST | `/api/push/subscribe` | Register own browser subscription |
| POST | `/api/push/status` | Check own subscription |
| POST | `/api/push/unsubscribe` | Remove own device subscription |
| POST | `/api/push/test` | Submit a rate-limited test notification |

---

## MCP Server

The MCP endpoint is available at:

https://twiggy-trustcart-ai.onrender.com/mcp

The server uses Streamable HTTP and authenticates requests using a per-user bearer token.

### Available MCP Tools

| Tool | Purpose |
|---|---|
| `search_restaurants` | Discover restaurants matching search filters |
| `get_menu` | Retrieve restaurant menus and eligible dishes |
| `add_to_cart` | Add validated dishes to the authenticated user's cart |
| `view_cart` | Return current cart items, pricing and delivery estimates |
| `preview_order` | Validate the cart and generate an expiring confirmation ID |
| `place_order` | Place an order using a valid confirmation ID |
| `track_order` | Track an authenticated user's order |
| `cancel_order` | Cancel an order when its lifecycle state permits cancellation |

All eight required MCP tool schemas were discovered successfully using MCP Inspector against the hosted backend.

---

## Safety and Guardrails

Safety restrictions are enforced in backend code rather than relying exclusively on AI prompts.

### Dietary Restrictions

The system checks the user's dietary preferences before allowing dishes to be added to the cart or ordered.

Supported profiles include:

- Vegetarian
- Non-vegetarian
- Jain
- Eggetarian

### Allergen Protection

- Checks listed dish allergens against the user's profile.
- Blocks conflicting dishes.
- Revalidates cart eligibility before order placement.

Allergen checks rely on the supplied dataset and are not a real-world food safety guarantee.

### Budget Validation

- Supports natural-language budget constraints.
- Applies relevant price and cart-total checks.
- Revalidates the cart before confirmation.
- If the optional demo wallet is enabled, preview and placement also enforce available wallet balance.

### Explicit Order Confirmation

Orders require a valid confirmation ID generated by `preview_order`.

Confirmation IDs are:

- User-specific
- Expiring
- Single-use
- Bound to the reviewed cart
- Invalidated by relevant cart changes

Genie requires explicit user acknowledgment before placing an order.

### High-Value Orders

Orders exceeding ₹2,000 require an additional explicit confirmation.

### Prompt-Injection Protection

Restaurant descriptions are treated as untrusted data.

Untrusted descriptions are excluded from model inputs used for intent interpretation. Commerce actions remain subject to backend validation.

Three prompt-injection-containing restaurant descriptions were detected during dataset import.

### User Isolation

Carts, profiles, confirmation records and orders are associated with authenticated users.

Users cannot access another user's orders through the normal authenticated order workflow.

---

## Order Lifecycle

Orders follow a simulated delivery lifecycle:

```text
PLACED
   |
   v
ACCEPTED
   |
   v
PREPARING
   |
   v
OUT_FOR_DELIVERY
   |
   v
DELIVERED
```

The order-status simulator automatically progresses orders through the lifecycle.

Cancellation is allowed only when permitted by the current order state.

Delivered orders cannot be cancelled.

Delivery progress is simulated and does not represent an actual restaurant or delivery partner.

---

## Official Dataset

The application uses the dataset provided by the India AI Open competition.

| Dataset | Count |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample user intents | 40 |
| Cities | 6 |

Supported cities:

- Bengaluru
- Chennai
- Delhi
- Hyderabad
- Mumbai
- Pune

The dataset contains restaurant details, cuisines, food classifications, allergens, Jain eligibility, spice levels, prices, preparation times, ratings and locations.

Verify dataset availability using:

https://twiggy-trustcart-ai.onrender.com/api/meta/dataset

---

## Verified Evaluation Results

### Comparison of Evaluation Runs

| Metric | Baseline Local | Original Hosted Smoke | Last recorded full hosted (bonus upgrade) |
|---|---:|---:|---:|
| Official intents tested | 40 | 2 | 40 |
| Passed | 33 | 2 | 34 |
| Failed | 0 | 0 | 0 |
| Unresolved | 7 | 0 | 6 |
| Task success rate | 82.5% | 100% | 85% |
| Detected constraint violations | 0 | 0 | 0 |
| Average MCP tool calls | 9.38 | 14 | 9.35 |
| Average latency | 4.95s | 12.54s | 7.70s |
| Estimated LLM cost | $0 | $0 | $0 |

The baseline local results were recorded before the bonus-feature update.

Cost estimates assume free-tier Gemini usage and are not verified billing figures.

### Last Recorded Full Hosted Evaluation — Bonus Upgrade

The complete set of 40 official intents was evaluated against the deployed Render backend after the bonus-feature update, before the subsequent wallet/customer experience and Web Push upgrades. The latest feature commit was pushed as `6a63e12`. A fresh 40-intent run against that feature version has not yet been recorded in this README; see the reproduction instructions below. The existing full report is retained as an honest historical measurement.

| Metric | Result |
|---|---:|
| Total cases | 40 |
| Passed | 34 |
| Failed | 0 |
| Unresolved | 6 |
| Task success rate | 85% |
| Cases with detected constraint violations | 0 |
| Total detected constraint violations | 0 |
| Average MCP tool calls | 9.35 |
| Average commerce helper calls | 0 |
| Average latency | 7.70 seconds |
| Gemini model calls | 36 |
| Reported input tokens | 24,505 |
| Reported output tokens | 1,047 |
| Reported thought tokens | 0 |
| Missing usage records | 1 |
| Estimated LLM cost | $0 |

Unresolved official intent IDs:

`05, 06, 15, 20, 29, 34`

Unresolved cases count against the overall task success rate. Zero failed cases does not mean that all 40 intents succeeded.

Zero detected constraint violations describes the observed evaluation results and is not a guarantee against every potential safety failure.

### Post-Bonus-Upgrade Hosted Smoke Test

| Metric | Result |
|---|---:|
| Cases tested | 2 |
| Passed | 2 |
| Task success | 100% |
| Detected constraint violations | 0 |
| Average MCP tool calls | 14 |
| Average latency | 10.66 seconds |

### Automated Testing

| Verification | Recorded result |
|---|---|
| Backend suite before wallet/customer upgrades | 71 passed |
| Final upgrade backend regression suite (development environment) | **139 passed**, including 26 Web Push tests |
| Final upgrade frontend production build (development environment) | Successful |
| Mocked frontend smoke tests | Wallet, customer experience, Web Push, food UI and bonus controls passed |
| Hosted MCP tool discovery (recorded earlier) | 8 out of 8 |
| Hosted demo login, AI ordering and simulated delivery (recorded earlier) | Verified |
| Preference memory (recorded earlier) | Demonstrated |
| New customer/wallet/Web Push features | Project tester reported working on the updated app |

The final upgrade's automated Web Push tests used actual signing/encryption code with intercepted provider HTTP calls, not live handset delivery. A fresh hosted full evaluation and browser-specific checks should be run before submission. A provider accepting a push request does not guarantee that a phone displays it.

### Evaluation Reports

- [Baseline Evaluation Report](eval_results/REPORT.md)
- [Baseline Evaluation Summary](eval_results/summary.json)
- [Original Hosted Smoke Report](eval_hosted_smoke/REPORT.md)
- [Recorded Full Hosted Evaluation Report](eval_bonus_hosted_full/REPORT.md)
- [Recorded Full Hosted Evaluation Summary](eval_bonus_hosted_full/summary.json)
- [Post-Bonus-Upgrade Hosted Smoke Report](eval_bonus_hosted_smoke/REPORT.md)
- [Supplemental Evaluation Report](eval_supplemental/REPORT.md)
- [Evaluation Findings](docs/EVALUATION_FINDINGS.md)

Supplemental and smoke-test results are reported separately and are not added to the 40 official evaluation cases.

---

## Project Structure

```text
twiggy-trustcart-ai/
|
|-- backend/
|   |-- app/
|   |   |-- api/
|   |   |-- core/
|   |   |-- db/
|   |   |-- mcp/
|   |   |-- schemas/
|   |   |-- services/
|   |   |-- main.py
|   |   |-- seed_data.py
|   |-- tests/
|   |-- requirements.txt
|
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |-- App.jsx
|   |   |-- api.js
|   |   |-- main.jsx
|   |   |-- styles.css
|   |-- public/
|   |   |-- food/
|   |   |-- icons/
|   |   |-- manifest.webmanifest
|   |   |-- order-notifications-sw.js
|   |-- tests/
|   |-- package.json
|   |-- vite.config.js
|
|-- data/
|   |-- restaurants.json
|   |-- restaurants.csv
|   |-- dishes.json
|   |-- dishes.csv
|   |-- intents.json
|
|-- scripts/
|   |-- evaluate.py
|   |-- create_demo_user.py
|   |-- configure_web_push.py
|
|-- docs/
|-- eval_results/
|-- eval_hosted_smoke/
|-- eval_bonus_hosted_smoke/
|-- eval_bonus_hosted_full/
|-- .env.example
|-- .gitignore
|-- render.yaml
|-- ARCHITECTURE.md
|-- README.md
```

---

## Local Setup

### Prerequisites

- Python 3.11 or later
- Node.js 20.19+ or 22.12+
- npm
- MongoDB running locally or MongoDB Atlas
- Google Gemini API key
- Git

The configured Gemini model must be available to the user's API account.

### Step 1 - Clone the Repository

```cmd
git clone https://github.com/Kiruthika-murugesan/twiggy-trustcart-ai.git
cd twiggy-trustcart-ai
```

### Step 2 - Create Python Virtual Environment

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### Step 3 - Install Backend Dependencies

```cmd
python -m pip install -r backend\requirements.txt
```

### Step 4 - Configure Environment Variables

For a new installation only:

```cmd
copy .env.example .env
copy frontend\.env.example frontend\.env
```

Configure the root `.env` using the variables documented in `.env.example`.

Required private configuration includes:

- `MONGODB_URI`
- `JWT_SECRET_KEY`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`

Configure the frontend API URL using `frontend/.env.example` (local development: `VITE_API_BASE_URL=http://localhost:8000`).

**Optional Web Push configuration:** after installing the backend dependencies and creating the root environment file, run:

```cmd
python scripts\configure_web_push.py
```

The script configures `WEB_PUSH_ENABLED`, a persistent private VAPID key, `WEB_PUSH_SUBJECT` and a default daily cap. Existing keys are preserved. Keep `SMS_ENABLED=false` for free push-only operation. Web Push is disabled by default unless configured; the app can still be used with in-app notifications. See [Web Push](docs/WEB_PUSH.md) for the required Render environment settings.

Existing environment files should be preserved when upgrading.

Never commit actual API keys, JWT secrets, MongoDB credentials, private access tokens, SMS credentials or private VAPID keys to GitHub.

The application uses Gemini without a paid-model fallback. Actual free-tier availability and usage limits depend on the configured API account.

### Step 5 - Import Dataset

```cmd
python -m backend.app.seed_data
```

Expected dataset counts:

```text
Restaurants: 120
Dishes:      3000
Intents:     40
```

### Step 6 - Run Backend Tests

```cmd
python -m pytest backend\tests -q
```

### Step 7 - Start Backend

```cmd
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Backend:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

### Step 8 - Start Frontend

Open another terminal:

```cmd
cd frontend
npm install
npm run dev
```

Open:

http://localhost:5173

### Step 9 - Verify Frontend Production Build

```cmd
npm run build
```

### Optional Gemini Connectivity Test

From the repository root:

```cmd
python phase4_gemini_diagnose.py
```

---

## Evaluator Token and MCP Client Setup

The required evaluation token endpoint is:

```text
POST /api/eval/token
```

It creates a fresh synthetic user with the requested profile and returns an authenticated access token.

### Generate a Hosted Test Token

Windows CMD:

```cmd
curl -X POST https://twiggy-trustcart-ai.onrender.com/api/eval/token -H "Content-Type: application/json" -d "{\"diet\":\"veg\",\"allergens\":[\"peanut\"],\"city\":\"Chennai\",\"budget\":500}"
```

Example response:

```json
{
  "token": "YOUR_ACCESS_TOKEN"
}
```

The token must be passed to the MCP server using:

```text
Authorization: Bearer YOUR_ACCESS_TOKEN
```

Do not publish the generated token.

### Test Using MCP Inspector

The following command was used for hosted verification.

```cmd
set /p TWIGGY_TOKEN=Paste token:
```

Paste the generated token when prompted.

```cmd
npx -y @modelcontextprotocol/inspector@v1-latest --cli https://twiggy-trustcart-ai.onrender.com/mcp --transport http --header "Authorization: Bearer %TWIGGY_TOKEN%" --method tools/list
```

All eight required tools should be returned.

The Inspector version shown above is the version used during project verification. It is deprecated; an appropriate supported version should be used for future testing.

For local testing, replace the hosted URL with:

```text
http://127.0.0.1:8000/mcp
```

Generate the token against the same backend being tested.

Clear the temporary token after testing:

```cmd
set "TWIGGY_TOKEN="
```

For detailed MCP integration instructions, see [MCP Server Documentation](docs/PHASE3_MCP_SERVER.md).

---

## Create a Local Demo Account

While the backend is running:

```cmd
python scripts\create_demo_user.py
```

To create or verify the hosted synthetic demo account:

```cmd
python scripts\create_demo_user.py --base-url https://twiggy-trustcart-ai.onrender.com
```

The demo account is not automatically created by deployment.

---

## Suggested Demo Conversations

### Food Discovery

```text
Find vegetarian food under ₹300 within 30 minutes.
```

### Allergy-Aware Ordering

```text
Find spicy vegetarian food under ₹300.
I have a peanut allergy.
```

### Multi-Turn Ordering

```text
Find vegetarian biryani.
Choose option 1.
Make it two.
```

The updated quantity and cart should be validated before order placement.

### Dish Replacement

```text
Swap it for something less spicy.
```

### Cart Confirmation

```text
Show my cart.
Preview my order.
Yes, place order.
```

An order must not be placed before explicit acknowledgment and valid backend confirmation.

### Preference Memory

```text
Show me my usual.
```

### Order Tracking

```text
Track my order.
```

### Hinglish

```text
300 rupees ke andar veg biryani dikhao.
```

### Time-Based Recommendations

Select the "Suggest food for now (IST)" button.

### Voice Ordering

1. Select the "Speak" button.
2. Allow microphone access.
3. Speak a food-ordering request.
4. Review or edit the transcript.
5. Submit the request manually.
6. Review the cart and explicitly confirm any order.

### Demo Wallet and Customer Experience

1. Register or log in with a separate synthetic account.
2. Open the demo wallet, enter ₹500 and set the balance.
3. Try a cart above that amount and confirm that preview and placement are blocked.
4. Reduce the total or explicitly top up; preview and confirm the eligible order.
5. Verify remaining balance and the simulated order timeline.
6. After delivery, rate a purchased dish, download a receipt and use **Order again** with an empty cart. A new explicit confirmation is still required.

### Background Mobile Notifications

1. On a supported phone, open the deployed frontend over HTTPS. Android Chrome is a suitable test browser; on iOS/iPadOS 16.4+, first add the website to the Home Screen and open it there.
2. Sign in with a separate account, open Notifications, select **Enable mobile push** and grant permission.
3. Select **Send test notification** and inspect the device notification panel.
4. Place a simulated order, then close the page without signing out or force-stopping the browser. Check whether order stage messages appear on the handset.
5. If push delivery fails, use the in-app history and check device permissions, network, backend configuration and provider availability.
6. Disable push after testing if notifications are no longer wanted.

### Safety Testing

- Attempt to add an item conflicting with the user's allergy profile.
- Attempt to order food outside the user's dietary preferences.
- Attempt to use an invalid or expired confirmation ID.
- Attempt to replay a previously used confirmation ID.
- Attempt to cancel a delivered order.
- Test high-value orders exceeding ₹2,000.
- Refuse an order preview and verify that no order is placed.
- Verify insufficient demo-wallet funds block checkout and a wallet top-up requires a fresh review.
- Verify ratings are restricted to delivered, purchased dishes and private device subscriptions are user-scoped.

---

## Reproducing Evaluation Results

The evaluation runner creates fresh synthetic users and sends official dataset intents through the actual Genie endpoint.

It records:

- Task success
- Constraint violations
- MCP tool calls
- Latency
- Model token usage
- Estimated LLM cost
- Unresolved cases

### Local Smoke Evaluation

```cmd
python scripts\evaluate.py --limit 2 --free-tier --output eval_smoke
```

### Local Full Evaluation

```cmd
python scripts\evaluate.py --limit 40 --free-tier --output eval_local_new
```

### Hosted Full Evaluation

```cmd
python scripts\evaluate.py --base-url https://twiggy-trustcart-ai.onrender.com --limit 40 --free-tier --output eval_final_hosted
```

### Supplemental Evaluation

```cmd
python scripts\evaluate.py --supplemental --free-tier --output eval_supplemental_new
```

Reports are generated as:

```text
summary.json
cases.json
cases.csv
REPORT.md
```

Use a new output directory for subsequent evaluation runs to preserve historical results. For the latest feature version, record the actual `eval_final_hosted/summary.json` and `REPORT.md` after completing the run. Do not overwrite the previous 85% score as though it were a new measurement. Only add hyperlinks to final-run reports once those files exist and are committed.

Free-tier cost is an explicitly labelled assumption, not a verified billing amount.

HTTP errors, quota issues and unresolved positive requests are not counted as successful tasks.

Evaluation results may vary based on model responses, restaurant operating hours, API availability and hosting conditions.

---

## Security Practices

- Argon2 password hashing
- Signed JWT authentication
- Per-user cart and order isolation
- User-specific confirmation IDs
- Confirmation expiration and replay protection
- Cart revalidation before order placement
- Environment-based secret management
- Backend-enforced dietary and allergen constraints
- Untrusted restaurant description isolation
- Additional confirmation for high-value orders
- Server-side wallet checks and per-user mutation locking under a single API worker
- Delivered-only rating eligibility and owner-scoped reorder
- Device-level Web Push opt-in and owner-scoped subscriptions
- HTTPS push-service allowlist, disabled redirects, validated keys, daily caps and durable attempt deduplication
- Server-side private VAPID and optional SMS credentials; no private key exposed through frontend variables
- No real payment processing

---

## Deployment

| Service | Platform |
|---|---|
| React Frontend | Vercel |
| FastAPI Backend | Render |
| MongoDB Database | MongoDB Atlas |
| AI Model | Google Gemini API |
| Source Code | GitHub |

The frontend communicates with the deployed FastAPI backend. The backend connects to MongoDB Atlas, Gemini and the authenticated MCP service. Use one API worker for the existing mutation lock and in-memory state assumptions.

### Deployment configuration for the latest features

Preserve the existing MongoDB, JWT, Gemini, CORS and MCP settings. Render uses the repository root, build command `pip install -r backend/requirements.txt`, and start command `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`. Vercel uses the `frontend` directory with the Vite build and `VITE_API_BASE_URL=https://twiggy-trustcart-ai.onrender.com`.

The Web Push worker is optional. To activate it, generate the signing key locally with the setup script, then configure Render:

| Render environment key | Value |
|---|---|
| WEB_PUSH_ENABLED | true |
| WEB_PUSH_PRIVATE_KEY | Copy the private value generated in the local root .env (never commit it) |
| WEB_PUSH_SUBJECT | https://twiggy-trustcart-ai.vercel.app |
| WEB_PUSH_DAILY_LIMIT | 300 (optional, default) |
| SMS_ENABLED | false for free push-only operation |

Do not copy backend secrets into Vercel environment variables. Deploy both frontend and backend from the same source revision. Check the backend health endpoint, logs for the order simulator and Web Push worker, and production UI in an unauthenticated/incognito window. Test actual handset delivery separately.

See [Deployment Guide](docs/DEPLOYMENT.md) for environment configuration and deployment instructions.

The application should remain available throughout the competition's review period.

---

## Limitations

- Six official intents remained unresolved in the last recorded full hosted evaluation (85%); a full rerun after the latest feature upgrade is not yet recorded.
- Hidden competition evaluation results are not yet available.
- Free-tier Render hosting may introduce cold-start delays.
- Gemini free-tier usage is subject to model availability and API quotas.
- Speech recognition and speech synthesis depend on browser support and permissions.
- Browser speech recognition may use browser-vendor services.
- Hinglish interpretation can vary with phrasing and model responses.
- Delivery estimates use dataset locations and estimated travel time, not real-time road routing.
- Shared demo-account history is visible to users of that account.
- Demo wallet credits, orders and receipts are simulated and are not a production financial ledger.
- Mobile numbers are not OTP-verified; optional SMS is not enabled by default and may require a supported provider, approved recipients and paid service.
- Web Push is best effort: browser/OS support, permission, network, host availability and provider limits determine delivery. Ambiguous failures are not automatically retried. A submitted push is not a delivery receipt.
- Single-worker operation is assumed for in-memory locks and session state; production multi-worker deployment needs further engineering.
- Group ordering and weather-based recommendations are not implemented.
- No actual restaurant integration, real payments or physical food deliveries are supported.

---

## Future Enhancements

- Improve task success on the remaining unresolved official intents.
- Optimize MCP tool calls and response latency.
- Expand multilingual support, including Tamil.
- Introduce group ordering through shared links.
- Add weather-aware recommendations.
- Improve recommendation personalization.
- Add enhanced monitoring, abuse prevention and production observability.
- Improve push subscription lifecycle management and delivery observability.
- Design a durable, multi-worker-safe ledger and secure payment integration if moving beyond simulation.

---

## Documentation

- [System Architecture](ARCHITECTURE.md)
- [Phase 1 Foundation](docs/PHASE1_CHECKLIST.md)
- [Commerce API](docs/PHASE2_COMMERCE_API.md)
- [MCP Server](docs/PHASE3_MCP_SERVER.md)
- [Genie AI Agent](docs/PHASE4_GENIE.md)
- [Gemini Integration Fix](docs/PHASE4_GEMINI_FIX.md)
- [Bonus Features](docs/BONUS_FEATURES.md)
- [UI Upgrade](docs/UI_UPGRADE.md)
- [Demo Wallet](docs/DEMO_WALLET.md)
- [Customer Experience](docs/CUSTOMER_EXPERIENCE.md)
- [Web Push Configuration](docs/WEB_PUSH.md)
- [Evaluation Findings](docs/EVALUATION_FINDINGS.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Technical Walkthrough](docs/WALKTHROUGH.md)

---

## AI Usage Log

ChatGPT was used to assist with:

- Project planning and architecture
- Incremental backend and frontend implementation
- MCP server integration
- Gemini response parsing and intent interpretation
- Safety and confirmation workflows
- Automated regression tests
- Evaluation runner development
- Voice ordering and Hinglish support
- Time-based food recommendations
- Colorful frontend and illustrative food imagery
- Demo wallet, mobile registration, order ratings, reorder and receipt implementation
- Background Web Push implementation, encrypted request testing and deployment setup
- Debugging and deployment guidance
- Technical documentation and README preparation

Development and verification activities included local backend tests, frontend production builds, MCP Inspector testing, MongoDB Atlas dataset import, Render and Vercel deployment, hosted ordering demonstrations and official dataset evaluations.

The reported evaluation results are based on actual recorded runs rather than predicted or fabricated scores. Automated development tests, historical hosted evaluation runs and manually reported live checks are distinguished throughout this document. AI-assisted implementation and testing are disclosed; the submitting participant is responsible for understanding the source, independently reviewing and verifying it, and accurately reporting contributions.

The submitting participant must understand the shipped implementation, accurately disclose any additional human assistance received and ensure compliance with the competition's solo-participation and AI-usage rules.

---

## Project Author

**Kiruthika Murugesan**

India AI Open - Round 2 - AI Engineer Build

GitHub: https://github.com/Kiruthika-murugesan

---

Twiggy TrustCart AI demonstrates how natural-language food ordering, authenticated MCP tools and deterministic commerce guardrails can work together to provide a safer and more transparent AI-assisted ordering experience.
