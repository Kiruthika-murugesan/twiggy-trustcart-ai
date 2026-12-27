# Free background Web Push: installation, deployment and test

This is an **overlay ZIP** for the existing Twiggy TrustCart AI repository. Extract its contents into the project root and accept replacement of matching files. It includes the previous wallet/customer-experience overlay plus Web Push. It does not contain your .env, API tokens, database contents, virtual environment, node_modules, dataset or existing food-image assets. Keep those existing files. The original public MCP tools and evaluator token contract remain unchanged.

## What changes

- The previous page-open device alerts are replaced with standard Web Push. A signed-in user must explicitly enable push on each device.
- The browser subscribes using a public VAPID key. The authenticated backend stores the subscription for the user's account and sends an encrypted notification for each new order stage from the order timeline: PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED and permitted cancellation.
- A service worker displays the notification independently of the page; a tap returns to the website's order history. An installable web app manifest supports Home Screen installation.
- A test button verifies submission to the browser push service. Disable push or explicitly sign out to remove the current browser subscription. Closing the page does not unsubscribe.
- Real SMS remains an optional separate integration; leave SMS_ENABLED=false to avoid SMS charges. Web Push does not send an SMS to the registered mobile number. It delivers to the opted-in browser/device without buying a messaging API.
- Push is best effort. An accepted provider request is not proof a handset displayed it. In-app history continues working. A free Render instance must be awake and connected to the database to dispatch. Sleep, network failures, device do-not-disturb, OS background restrictions, browser support, denied permission and provider limits can delay or prevent delivery.

## 1. Local Windows CMD setup

Stop any running backend before replacing files. Keep your existing private .env.

```cmd
cd /d "C:\Users\HP\Desktop\TCS CODES\twiggy-trustcart-ai"
.venv\Scripts\activate
python -m pip install -r backend\requirements.txt
python scripts\configure_web_push.py
python -m pytest backend\tests -q
cd frontend
npm run build
cd ..
```

The script writes WEB_PUSH_ENABLED=true, a persistent P-256 private signing key, the public contact URL and a daily limit in root .env. It preserves the key if run again. Do not regenerate it on every deployment: changing it invalidates existing subscriptions. Do not share the key. If the existing key is invalid the script stops rather than silently replacing it.

Optional local test: in one terminal run `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. In another run `cd frontend` then `npm run dev`. The frontend must target the same backend through its existing VITE_API_BASE_URL. Verify the backend logs say "Web Push worker started." localhost is useful for testing the computer's own notifications, but not the phone's subscriptions.

## 2. Deploy to existing Render + Vercel projects

In Render, select the existing Twiggy backend web service, open Environment and add the following keys. Open your local .env privately to copy the private value. Use raw values without quotes or square brackets.

| Key | Value |
|---|---|
| WEB_PUSH_ENABLED | true |
| WEB_PUSH_PRIVATE_KEY | exact private value generated in root .env |
| WEB_PUSH_SUBJECT | https://twiggy-trustcart-ai.vercel.app |
| WEB_PUSH_DAILY_LIMIT | 300 (optional) |
| SMS_ENABLED | false (if you want free Web Push only) |

Keep existing MongoDB, JWT, Gemini, CORS, MCP and other environment variables. No new Vercel environment variable is needed; do not upload the VAPID private key to Vercel, put it in a VITE_ variable, or commit it.

From the project root, use targeted Git staging. The previous wallet/customer files are also staged if not committed yet.

```cmd
git check-ignore -v .env frontend/.env
git add .env.example backend/app backend/tests backend/requirements.txt frontend/src frontend/index.html frontend/public/order-notifications-sw.js frontend/public/manifest.webmanifest frontend/public/icons frontend/tests scripts/configure_web_push.py docs/WEB_PUSH.md docs/CUSTOMER_EXPERIENCE.md docs/DEMO_WALLET.md
git diff --cached --stat
git status
git commit -m "Add free background Web Push order notifications"
git push origin main
```

Review the staged list before committing; do not stage .env or raw eval/token dumps. Deploy the same commit to both hosts. Keep the existing Render build command `pip install -r backend/requirements.txt`, backend start command (single API worker), root directory and existing Vercel frontend settings. In Render's logs confirm: MongoDB connected, order simulator started, Web Push worker started and MCP endpoint ready. In Vercel confirm the production deployment is Ready. If the service worker from the previous version is still installed, reload the production site and allow the new worker to activate.

## 3. Test on the actual mobile

### Android

1. Open https://twiggy-trustcart-ai.vercel.app in Chrome on the phone.
2. Sign in with the account that will place the order.
3. Go to **Notifications**, select **Enable mobile push**, then allow the browser notification permission.
4. Select **Send test notification**. Check the phone's notification shade. The site reports submission, not handset receipt.
5. Close the page (do not sign out and do not force-stop the browser). Place a small simulated order from a laptop signed in to the same account, or from the phone and immediately close the page. Verify the device notifications as the simulator runs.

### iPhone/iPad

Requires iOS/iPadOS 16.4 or later with the website added to the Home Screen. Open the production URL in Safari, Share > Add to Home Screen, open the installed Twiggy icon, sign in, and follow the same opt-in/test steps. Permission must be requested after a direct user action. No Apple Developer Program enrollment is required for this browser feature.

If the phone does not receive the test, check the operating system notification settings for Chrome or the installed web app, browser permission, Internet connection, security/HTTPS, both deployments and logs. Test with an account you control. If the app reports expired subscription, re-enable it. A phone number alone is not a Web Push subscription.

## 4. Technical overview and safeguards

- `GET /api/push/config`: authenticated public key and availability.
- `POST /api/push/subscribe`, `/status`, `/unsubscribe`, `/test`: authenticated and scoped to the user's device. Evaluation JWT users cannot enable push.
- The `web_push_subscriptions` collection contains at most three devices per account (single-worker assumption), including opaque endpoint and public encryption/auth keys. Do not publicize these values. Restrict database access. Endpoint validation restricts HTTPS to known browser push domains, checks key format, and disables HTTP redirects. No user-supplied arbitrary outbound URL is permitted.
- The backend records push eligibility at checkout, without a network call. The background worker reads the durable order timeline and considers only subscriptions created by order placement. It atomically records each order/status/device attempt (unique hash) before submission, preventing deliberate duplicate sends after restart. Ambiguous failures are not retried; attempts expire after seven days. Stale orders older than 24 hours are not replayed. Provider 404/410 removes the expired subscription. Per-user and global caps bound notification traffic. Test rate limit is 30 seconds per device.
- Notifications contain fixed generic order status text and a pseudonymous order tag; no restaurant, food, price, address, profile, phone or model-generated text is exposed on the lock screen. Already submitted notifications may still appear after disable/sign-out.
- The existing order simulator, wallet, food restrictions, confirmation gates and all eight MCP tools are unchanged in behavior. No additional provider account or billing plan is required for Web Push itself; hosting limits still apply.

## 5. Verification performed for this package

Offline regression: 139 backend tests passed, including 26 Web Push tests. The real pywebpush library generated signed/encrypted requests using a generated VAPID key; provider HTTP calls were intercepted, including redirect rejection and expired subscriptions. Vite production build and UI smoke tests for Web Push, customer features, wallet, food UI and bonus controls were tested with mock APIs. No live push service or mobile handset was contacted. After your deployment, follow the mobile test above and record actual delivery results in README only after seeing them.

If using the public demo account, be aware it is shared; enable your personal device only for a separate test account and disable it after demonstration.

Official references:
- https://developer.mozilla.org/en-US/docs/Web/API/Push_API
- https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe
- https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/
- https://pypi.org/project/pywebpush/
