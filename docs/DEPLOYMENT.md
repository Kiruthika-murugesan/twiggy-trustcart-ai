# GitHub / Render / Vercel
The Vite frontend can be static-hosted on Vercel. The Python service needs a long-running process for MCP Streamable HTTP sessions, shared chat state and the order simulator. Use a separate backend host (Render is one option); MongoDB Atlas stores durable data. Free hosting can sleep, quota or cold-start; verify availability and provider terms, especially the competition deadline and 31 Jan review period. No paid subscription is required by the code.

## 1. Verify locally first
Follow the root README. Run all tests, build frontend (`cd frontend && npm run build`) and run the actual 40-intent evaluation. Review cases, fix real failures and repeat as needed. Preserve the real results in the repository.

## 2. Public repository
Create a NEW public repository on https://github.com/new named twiggy-trustcart-ai. Do not initialize with a README since there is already one. From existing project directory:

```cmd
git status
git init
git add .
git status --short
git diff --cached --stat
```

Inspect staged filenames: no .env, frontend/.env, API keys, credentials, tokens, .venv, node_modules or MCP raw output. If a secret was ever committed, rotate the credential and remove it from Git history before public push. Do not invent commit history.

```cmd
git commit -m "Complete Twiggy Genie commerce, MCP, agent, safety and evaluation"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/twiggy-trustcart-ai.git
git push -u origin main
```

If your local repo already has a remote, use `git remote -v` and update only if needed. Open public repository in incognito.

## 3. MongoDB Atlas
Create a free Atlas database deployment using your own account; create a strong dedicated database user with read/write access to the application database. Configure Network Access for your backend host's outgoing IPs where possible. If your backend uses changing outbound IPs, broad network access (0.0.0.0/0) is less secure; restrict it if you can, use a strong unique password, TLS connection URI and least privilege. Copy the Atlas driver URI; URL-encode special password characters. Keep it secret, set only on backend. Do not point production at your machine's localhost MongoDB.

## 4. Backend on Render
Create a Python web service connected to the GitHub repo at repository root, free plan if available. Either use render.yaml Blueprint or set manually:
- Build command: `pip install -r backend/requirements.txt`
- Start: `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --workers 1`
- Health check path: /api/health
- Python version: 3.11.11 (if supported by provider, otherwise compatible 3.11)
- Ensure a single worker because locks, streaming sessions and pending chat confirmations live in memory.

Environment variables:
| Key | Value |
|---|---|
| MONGODB_URI | Private Atlas connection string |
| MONGODB_DB | twiggy_genie |
| JWT_SECRET_KEY | Private random secret, at least 32 random bytes |
| GEMINI_API_KEY | Your verified free-tier key |
| GEMINI_MODEL | Your already-tested model |
| PORT | 10000 |
| AUTO_SEED_DATASET | true |
| MCP_INTERNAL_URL | http://127.0.0.1:10000/mcp |
| MCP_PUBLIC_URL | https://YOUR-BACKEND.onrender.com (no trailing /mcp) |
| MCP_ALLOWED_HOSTS | ["YOUR-BACKEND.onrender.com","127.0.0.1:*","localhost:*"] |
| MCP_ALLOWED_ORIGINS | ["https://YOUR-BACKEND.onrender.com","https://YOUR-FRONTEND.vercel.app","http://127.0.0.1:*"] |
| CORS_ORIGINS | ["https://YOUR-FRONTEND.vercel.app","http://localhost:5173"] |

Replace placeholders with actual URLs. The JSON arrays are strings entered as environment values. Generate JWT secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and store it securely. On startup seed if database counts are incomplete. Check /api/health and /api/meta/dataset after deployment; if counts are not correct, inspect host logs, Atlas authentication and network rules. Change CORS after Vercel assigns the actual URL and redeploy. Cold starts and rate limits may delay the first request.

## 5. Vercel frontend
Import the same GitHub repository using https://vercel.com/new. Root Directory: frontend. Framework preset: Vite. Build: npm run build. Output: dist. Set ONLY `VITE_API_BASE_URL=https://YOUR-BACKEND.onrender.com` (no /api). Deploy. Set production CORS and MCP origin on backend to the exact Vercel site origin. Redeploy backend and frontend after env edits when required. Open the Vercel site and create a new user in incognito.

## 6. Final live checks
- Public frontend works while your laptop and local servers are off.
- Public backend /api/health is connected and /api/meta/dataset reports 120/3000/40.
- Generate fresh /api/eval/token on hosted API and test all 8 MCP names with Inspector on public /mcp, not localhost.
- Create/verify the dummy login: `python scripts/create_demo_user.py --base-url https://YOUR-BACKEND.onrender.com`.
- Search, choose, review, decline, choose again, confirm, see live cart, status timeline and delivered. Try allergy/diet traps, invalid confirmation, high-value flow and two-user isolation.
- Run a hosted evaluation or representative smoke run using `--base-url`; save honest final reports and commit.
- Replace placeholders in README with actual frontend and backend URLs. Push changes and check that website still works.
- Submit the actual GitHub repo URL and Vercel public site URL. Links lock on submission. Do not claim completion until both are verified; keep service available until required review end.
