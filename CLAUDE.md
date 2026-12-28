# AutoML report tool

Resume project for ML Engineer and Data Scientist roles. Owner: final-year CSE (AIML) student,
intermediate level. Spec: `docs/SPEC.md`. Phases: `docs/PLAN.md`.

## Rules
- If anything is uncertain, ask. Never assume.
- Be economical with tokens: short answers, don't reread unchanged files.
- No extra docs or features that were not asked for.
- Say which tools or connections are needed and why.
- Never ask for secrets in chat; say where to put them.
- The owner must be able to explain every ML decision: give the reason in a line or two.
- Free services only. Verify current limits before relying on them.
- UI must not look like a generic AI-generated site.
- Work one phase at a time; wait for approval before the next.

## Stack
- `frontend/`: React, Vite, JavaScript. Render static site.
- `backend/`: Python 3.11, FastAPI, scikit-learn, pandas, SQLAlchemy. Render free web service.
- Database: Neon Postgres. Regions: Singapore.

## Budget
- API: 512 MB RAM, 0.1 CPU, sleeps after 15 idle minutes, no persistent disk.
- One training run at a time, `n_jobs=1`.

## Secrets
- Local: `backend/.env` (gitignored): `DATABASE_URL`, `JWT_SECRET`.
- Deployed: Render environment variables.

## Commands (available from Phase 1)
- Backend, in `backend/`: `python -m venv .venv`, `.venv\Scripts\activate`,
  `pip install -r requirements.txt`, `uvicorn app.main:app --reload`, `pytest`
- Frontend, in `frontend/`: `npm install`, `npm run dev`, `npm run build`
