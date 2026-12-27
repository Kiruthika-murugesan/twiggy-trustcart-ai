# Customer experience upgrade

This additive overlay includes the earlier demo-wallet upgrade. Extract it into the working project root after the colourful UI and bonus updates. Replace matching source files. No new third-party Python or npm dependency is required for the runtime. Existing `.env`, `frontend/.env`, data, assets and Git history must stay in place.

## What changed

- **Registration:** the web signup form requires an Indian mobile number. Backend validation normalizes common ten-digit / +91 formats. SMS consent is optional and can be changed in Profile. Account authentication remains email/password; the number is not OTP-verified by this app. Older REST clients, shared demo accounts and the public evaluation-token contract can still work without a phone.
- **Order notifications:** the recent-order feed shows placed, accepted, preparing, out for delivery, delivered and allowed cancellation. This update replaces page-only device alerts with opt-in background Web Push. Follow [Web Push setup](WEB_PUSH.md) to enable it; on a compatible mobile browser it can show OS notifications while Twiggy is closed. Device permission, provider, connectivity and live backend availability determine delivery. History remains the fallback (latest eight orders and up to thirty recent status events).
- **Optional actual SMS:** a server-side Twilio adapter processes durable order timelines in a separate background worker. Sending is off by default, only user-consented, operator-authorized numbers are permitted, and evaluation users never send SMS. No phone number or provider secret appears in the order output, receipt or MCP tools. Order placement, wallet debits and the simulator do not wait for provider requests. Every stage gets its own atomic attempt claim; failures or ambiguous timeouts are never automatically resent. A global daily attempt cap (default 20 UTC-day attempts) bounds abuse and potential fees. SMS accepted by the API is shown as submitted, not proof of delivery.
- **Food ratings:** one integer rating from 1 to 5 per dish in the authenticated user's delivered simulated order; optional private feedback up to 400 characters. An atomic database condition prevents duplicates. No rating before delivery, for another user, for a cancelled order or for a dish not ordered. Menus show aggregate demo customer ratings separately from the official seed dataset's ratings.
- **Order again:** only from the user's delivered orders and only with an empty cart. Current prices, availability, quantity, city and dietary/allergen eligibility are revalidated. The action merely rebuilds a cart; wallet review and explicit checkout remain mandatory. There is no automatic payment or order.
- **Download receipt:** newline-delimited text receipt with immutable order items, prices, total, and order ID; it is explicitly marked simulated, not a tax invoice or proof of payment. It contains no phone or address.
- **Wallet:** user-entered simulated funds, remaining balance, preview/placement balance enforcement, insufficient-funds warnings, and cancellation credit restoration. See DEMO_WALLET.md. The wallet stays opt-in to preserve evaluation compatibility.

## Deploy using free/default mode (recommended for judging)

Leave SMS_ENABLED false or omit all SMS variables. Registration, in-app updates, ratings, reorder, receipts and wallet are usable without any additional provider. Free browser Web Push requires the separate VAPID configuration in WEB_PUSH.md; it does not require an SMS provider. Both Render and Vercel must deploy this same commit. The original eight MCP tools, typed schemas and /api/eval/token contract do not change. Single-worker deployment remains required for the existing commerce lock and state assumptions.

## Optional real SMS setup (only for the owner's authorized test numbers)

This integration does not ship credentials or activated SMS service. A compatible Twilio messaging account/sender, permitted custom body, and supported India route are required. Trial accounts may restrict content to predefined templates, recipients to verified numbers and country. A trial might not support these custom status messages. Billing and regulatory/route requirements vary; do not enable unless the account supports the messages and you accept any charges.

1. Read the official [Twilio Messages API](https://www.twilio.com/docs/messaging/api/message-resource), [trial restrictions](https://www.twilio.com/docs/usage/trials), and [India SMS guidelines](https://www.twilio.com/en-us/guidelines/in/sms).
2. Obtain an approved compatible numeric sender (international E.164 format) and authorize/verify only test recipient numbers that you control and that have consented. This code does not support domestic DLT template provisioning or arbitrary public recipient verification. Do not add other people's numbers.
3. In Render > Web Service > Environment, add these server-only keys. Values shown below are placeholders, except the boolean/limit. JSON list syntax is required for SMS_ALLOWED_NUMBERS.

| Key | Example |
|---|---|
| SMS_ENABLED | true |
| TWILIO_ACCOUNT_SID | Your AC-prefixed account SID |
| TWILIO_AUTH_TOKEN | Your private Twilio auth token |
| TWILIO_FROM_NUMBER | Your approved +country-code sender |
| SMS_ALLOWED_NUMBERS | ["+91YOURNUMBER"] (replace with a real authorized E.164 number, no placeholder text) |
| SMS_DAILY_LIMIT | 20 (1–100 allowed) |

Never commit credentials, phone lists or real mobile numbers to Git. Never set secrets in Vercel VITE variables. For a local test, copy the same keys privately into your root .env; do not replace the whole file. Restart/redeploy the backend. Register a separate test account with the authorized mobile and opt in; new orders only are eligible. A phone change or opt-out suppresses subsequent attempts for that order (a send already in flight cannot be recalled). Restore SMS_ENABLED=false to stop new attempts; redeploy.

4. Place a small simulated order, explicitly confirm it, and check the notification feed through delivery. Check the provider console and test handset. The app labels API success "SMS submitted to provider"; provider/handset delivery must be independently confirmed. A failed/unknown attempt is not retried. Old pending orders beyond 24 hours are not backfilled; a sleeping free-tier host cannot send until awake. No delivery receipt callback or production OTP verification is implemented. The in-app feed stays available in all cases.

No real SMS has been sent by the offline development tests.

## API endpoints

- POST /api/auth/signup — existing schema plus profile.mobile_number and profile.sms_opt_in; UI requires a number, REST maintains optional fields for old callers.
- PUT /api/profile — authenticated updates and consent; preserves phone settings if a legacy caller omits them.
- GET /api/orders — existing order history plus sanitized SMS submission states and private owner-only dish ratings.
- POST /api/orders/{order_id}/ratings — body {"dish_id":"D0001","stars":5,"comment":"Nice"}; only delivered purchased dishes.
- GET /api/orders/customer-ratings?restaurant_id=R001 — authenticated, anonymous aggregate counts and averages only.
- POST /api/orders/{order_id}/reorder — creates a reviewed cart from a delivered order; never confirms checkout.

Review comments are not provided to Gemini or MCP. All interactions continue to use the original guardrails.

## Verification

Run from Windows CMD at the project root:

    python -m pytest backend\tests -q
    cd frontend
    npm run build
    npm install --no-save --package-lock=false jsdom
    node tests/customer-ui-smoke.mjs
    node tests/wallet-ui-smoke.mjs
    node tests/food-ui-smoke.mjs
    node tests/bonus-ui-smoke.mjs

The UI scripts require jsdom only for tests; it is not a runtime dependency. The offline checks passed 112 backend tests (including 29 new customer-experience tests and 13 wallet tests) with one pre-existing token-audience test module excluded due to missing Argon2 bindings in the development environment. The production build and all four mocked UI scripts passed. This is not a new hosted evaluation score, real SMS test, or physical delivery test.

Use a fresh synthetic account for live testing. Avoid editing the judge demo account's balance or profile. After deployment recheck original hosted MCP tools/list and official evaluation smoke cases. Keep prior full evaluation results intact and report new runs honestly.
