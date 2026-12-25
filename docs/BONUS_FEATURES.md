# Bonus feature upgrade — 25 Dec 2026

This is an incremental overlay for the already deployed Round 2 version (commit containing the final hosted evaluation documentation). It does not replace README.md, ARCHITECTURE.md, data files, existing evaluation artifacts, environment variables, package manifests, or MCP contracts. Back up or commit your own code edits before extracting. The three existing source files in this overlay will be replaced. No new production dependency, API key or paid model is required.

## New capabilities

| Feature | Implementation | Limitations |
|---|---|---|
| Voice ordering input | Browser SpeechRecognition / webkitSpeechRecognition, English (India); final transcript is inserted into editable chat input, never auto-submitted. | Browser, language support, network, HTTPS/localhost and microphone permission matter. Browser-vendor recognition services may process audio. Chrome or Edge recommended; typing still works when unsupported. Speech accuracy is not guaranteed. |
| Spoken Genie replies | Optional read-replies toggle (off by default) and Read last reply button using SpeechSynthesis. Only user-visible validated text is spoken. | Available voices and playback depend on the browser/device. |
| Hinglish | Gemini structured intent instructions + deterministic backstops for common Roman Hindi/English budget, ETA, allergen, spice and dietary phrases. Replies and approval buttons remain English. | Not a complete Hindi translation engine; complex wording may require clarification. Live Gemini must be tested with the project's own API key. |
| Time-of-day food suggestions | Authenticated chat command `Suggest food for this time of day` (also a visible button), IST meal time determined server-side, dataset dish-name ranking using the existing eligible MCP search. Profile default budget is applied for this feature. | Suggestions are based on typical dish types, not a real restaurant breakfast menu. If no typical dish matches, eligible alternatives are labelled; if no eligible item matches, no unsafe fallback occurs. Availability still depends on restaurant opening hours. |

Voice transcripts never automatically send chat requests, select a dish or confirm an order. The existing explicit English approval button and confirmation ID are still required. The browser can insert a misheard transcript; always inspect it before submitting. All meal-time suggestions are read-only until the user chooses an option; checkout still goes through the existing backend safety checks. No new MCP tools or agent endpoints are introduced.

## Installation (Windows CMD)

1. Ensure VS Code's project root is the existing `twiggy-trustcart-ai` folder (not a new nested folder). Run `git status` and back up any custom changes.
2. Extract the ZIP directly into the existing project root. Allow replacement of the matching source files only.
3. Run:

```cmd
.venv\Scripts\activate
python -m pytest backend\tests -q
cd frontend
npm run build
cd ..
```

4. If you want to test locally, restart Uvicorn from the project root and restart Vite. Existing root and frontend `.env` files remain untouched. It is also possible to deploy directly after local build/tests. After push, wait for both Render and Vercel to finish deploying. Do not change existing Render/Vercel environment variables.

5. Stage only the upgraded sources, documentation and tests:

```cmd
git add backend/app/services/bonus.py backend/app/services/genie.py backend/tests/test_bonus_features.py frontend/src/components/GenieChat.jsx frontend/src/components/genie.css frontend/src/components/useGenieVoice.js frontend/tests/bonus-ui-smoke.mjs docs/BONUS_FEATURES.md README.md
git diff --cached --stat
git commit -m "Add safe voice ordering, Hinglish and meal-time suggestions"
git push origin main
```

Do not add `.env`, API credentials, tokens, node_modules, or raw MCP outputs. The README file is intentionally omitted from the overlay so previously measured results and production URLs are preserved. Before staging README, add a bonus section/link and describe the results actually verified. In the AI usage log, disclose AI assistance for this upgrade. Label all earlier 40-intent/2-intent evaluation numbers as pre-bonus baseline until a new run on the updated code is completed.

## Verification

Development workspace verification: all **71 backend tests** passed (58 existing + 13 new); Vite production build succeeded; four UI smoke assertions passed with a simulated DOM, mocked speech and API. Those are not real microphone or hosted Gemini tests. Genuine browser/production testing is still required.

Optional mock frontend smoke test (no extra runtime dependency; jsdom is a temporary developer dependency only):

```cmd
cd frontend
npm run build
npm install --no-save --package-lock=false jsdom
node tests\bonus-ui-smoke.mjs
cd ..
```

### Live manual checklist

Open the actual frontend `https://twiggy-trustcart-ai.vercel.app` in Chrome/Edge and sign in with the synthetic demo account. If the cart is nonempty, clear it using the dashboard before placing another test order.

1. **Voice recognition:** click Speak, allow the microphone, say `Find vegetarian food under 300 rupees`. The editable input should contain the transcript. Check that no tool call or order occurs until you explicitly press Send. Edit incorrect transcription before sending.
2. **Voice output:** press Read last reply or turn Read replies on, then submit a request. Listen for the text response. Turn off/stop audio. Verify text fallback when browser speech is unavailable.
3. **Hinglish:** send `300 rupees ke andar veg biryani dikhao`. Verify all offered dishes are veg and under the explicit total constraint. If no matching dish exists, a no-match reply is correct. Try `30 minute mein 500 rupees ke andar veg khana dikhao, bina moongfali`. Verify eta/budget/allergen limits and no automatic order. For a real allergy profile, backend safety is also enforced. The catalog simulation is not a real allergy safety guarantee.
4. **Meal timing:** click Suggest food for now (IST). Check the label corresponds to the current Indian time (breakfast 05:00–10:59, lunch 11:00–15:59, evening snack 16:00–18:59, dinner 19:00–22:59, late-night meal otherwise). Typical matching food should be offered if available within saved profile/budget; a labelled fallback/no-match is correct. The cart and orders must remain unchanged until a choice is made.
5. **Checkout regression:** select an eligible option, inspect cart and preview, decline once, request a fresh preview, explicitly confirm. Verify live tracking. Do not claim that speaking by itself confirms a purchase. Orders are simulated.
6. **Public MCP:** use the existing authenticated Inspector `tools/list` procedure to check 8 of 8 tools still exist.
7. **Hosted evaluation:** run a small smoke test first; preserve original baseline reports:

```cmd
python scripts\evaluate.py --base-url https://twiggy-trustcart-ai.onrender.com --limit 2 --free-tier --output eval_bonus_hosted_smoke
```

If quota/time permits, refresh the full report instead of claiming prior performance is unchanged:

```cmd
python scripts\evaluate.py --base-url https://twiggy-trustcart-ai.onrender.com --limit 40 --free-tier --output eval_bonus_hosted_full
```

Document only observed results; the free-tier cost flag is an assumption, not billing proof. No guarantee is made about bonus points or selection. Group ordering and weather suggestions are not implemented in this upgrade.
