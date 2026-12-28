# AutoML report tool: plan

Each phase ends with its checks passing locally and on Render, then your go-ahead for the next.

## Phase 1: bare app, deployed
Build: Vite React page, FastAPI `/health` that queries Neon, public GitHub repo, Render static site
and web service (Singapore).
You: create the Render account, the Neon project (Singapore) and an empty GitHub repo.
Accept: the live page shows "API ok, database ok", including after the server has slept.
Check: `pytest`, `npm run build`, open the live URL.

## Phase 2: accounts
Build: users table, sign-up, login, logout, protected routes.
Accept: AC1, and 401 without a token.
Check: `pytest` for auth; sign up on the live site.

## Phase 3: upload and data checks
Build: upload, limits, preview, target and type choice, column handling, quality checks, 4 samples.
Accept: AC3; each sample previews with the right problem type.
Check: `pytest` with bad, edge-size and sample files.

## Phase 4: training engine and benchmark
Build: pipelines, 3 models, CV, holdout, metrics, winner; benchmark script for a worst-case file.
Accept: AC7; AC9 measured on Render with peak memory under 450 MB. If it fails, we agree new limits.
Check: `pytest`; benchmark log from Render.

## Phase 5: runs and reports
Build: background run, progress polling, saved report, report page, history.
Accept: AC2, AC8, AC10; a second run while busy gets a clear message.
Check: `pytest`; kill the server mid-run locally.

## Phase 6: explanations and warnings
Build: permutation importance, coefficients, 5 warnings in plain language.
Accept: AC4, AC5, AC6. AC9 re-measured with explanations included.
Check: `pytest`; read the leaky sample's report together.

## Phase 7: download
Build: self-contained HTML download, print stylesheet.
Accept: AC11.
Check: open the HTML offline; Save as PDF in Chrome.

## Phase 8: design
You: send a screenshot of what you like on novation.be. I propose palette and fonts; you approve.
Build: styling, scroll animation, mobile layout, a readable data preview table.
Accept: AC12.
Check: browser at 360 px and 1440 px, with reduced motion on.
