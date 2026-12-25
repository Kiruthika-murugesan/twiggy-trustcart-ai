# Twiggy Genie — colourful food UI upgrade

Frontend-only overlay for the post-bonus project (commit 8817380 and the subsequent
README/evaluation commit 121dc76). The original backend, MCP contracts, API client,
environment configuration, voice hook, package manifest and scoring reports stay
unchanged.

## Changes
- Warm mango, coral, cream and leafy-green palette; new food hero on signup and
  signed-in home, shared brand and navigation for Genie, Discovery, Cart, Orders.
- Signed-in profile toggles from the header instead of consuming the whole
  landing screen. The original signup/login/profile forms and API operations
  remain in place.
- Clickable cuisine category tiles connected to existing restaurant filters.
- Restaurant, menu, Genie recommendation, both carts, recent-order and live
  tracking images. Manual menu scrolls into view when selected.
- Improved readable cards, confirmations, tool trace, voice controls and
  responsive layouts. Status and dataset info tucked into a details panel.
- Display of actual backend cart delivery fee and disabled manual Add button
  for dishes explicitly marked ineligible; backend remains authoritative.

## Assets
The 13 WebP images in frontend/public/food were generated for this project.
They depict illustrative food categories (not real restaurant photos or exact
menu dishes). Mapping by dish name or cuisine affects display only, never
eligibility, identity, allergens, price, ETA, availability or orders. No runtime
external photo service or extra API key is needed.

## Install and check (Windows CMD)
Extract the overlay at project root; allow replacement of its existing frontend
files only. Keep both .env files intact. Run:
```cmd
cd frontend
npm run build
npm run dev
```
For local integration, keep the backend running as previously configured.

Optional mocked test commands:
```cmd
npm install --no-save --package-lock=false jsdom
node tests/food-ui-smoke.mjs
node tests/bonus-ui-smoke.mjs
```
These tests run the production JavaScript bundle against a mocked API, rather
than the live service. They do not verify actual rendered CSS, real microphone
permissions, live backend availability or external model outcomes. Production
build and both mocked test files passed during packaging. The local headless
browser executable was unavailable, so the final responsive appearance needs
checking in Chrome/Edge before pushing. No backend is included or changed.

Check desktop and mobile views, login/signup, profile editing, category filter,
manual cart, Genie chat options, confirmation and live order tracking. Run
a test using a fresh synthetic profile after Vercel redeployment. The
previous backend 71-test result and previous 40-case hosted eval refer to the
prior tested version; no backend modifications were made in this overlay.
