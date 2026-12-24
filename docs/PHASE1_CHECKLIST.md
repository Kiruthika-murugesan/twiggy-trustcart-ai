# Phase 1 completion checklist

- [ ] Python 3.11+ verified
- [ ] Node 20.19+ or 22.12+ verified
- [ ] MongoDB service or Atlas connection working
- [ ] Root `.env` created and JWT secret changed
- [ ] Backend dependencies installed
- [ ] FastAPI starts at port 8000
- [ ] `/api/health` reports MongoDB connected
- [ ] Official data import reports 120 / 3,000 / 40
- [ ] `/api/meta/dataset` reports `seeded: true`
- [ ] Frontend starts at port 5173
- [ ] Signup creates an account
- [ ] Login works
- [ ] `/api/auth/me` returns the signed-in profile
- [ ] `/api/eval/token` accepts a direct profile body and returns `token`
- [ ] `python -m pytest backend/tests -q` passes

Do not begin Phase 2 until these are checked locally.
