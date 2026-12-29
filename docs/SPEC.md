# AutoML report tool: spec

## Goals
- A logged-in user uploads a CSV, picks a target and gets an honest, explained model report.
- Binary classification, multiclass classification and regression.
- Runs entirely on free tiers. Every ML decision is simple enough to defend in an interview.

## Non-goals (v1)
Hyperparameter search, SHAP, per-row explanations, model download or prediction API, password
reset, email verification, social login, guest access, share links, report deletion, keeping
uploaded data, time-series validation, text modelling, server-made PDFs.

## User flow
1. Sign up or log in (email + password).
2. Upload a CSV or pick a sample.
3. Preview the data, pick the target, confirm or change the problem type.
4. Start the run and watch its progress.
5. Read the report: data quality, warnings, model comparison, explanations.
6. Download it as HTML, or "Save as PDF" from the browser. Reopen it later from history.

## Limits (benchmarked on Render, including explanations)
- 5 MB, 20,000 data rows, 50 columns, at most 20 classes.
- Files must be comma-separated UTF-8.
- At least 50 rows with a target; each class needs at least 5 rows.
- One run at a time on the server; others are told it is busy.
- Run under 2.5 minutes, excluding the roughly 1 minute server wake-up.

## ML decisions
- **Problem type:** non-numeric target, or at most 20 distinct integer values, means classification;
  otherwise regression. The user can override.
- **Columns:** drop constant, ID-like and free-text columns, each with a notice. ID-like means at
  least 95% unique and either text, or whole numbers that are named like an ID or simply count up.
  Free text means an average of 4 or more words and more than 20 distinct values. Dates become
  year, month and weekday.
- **Cleaning, listed in the report:** `?`, `-`, `none`, `unknown` become missing; a text column
  becomes numeric if at least 95% of values read as numbers once currency signs, separators and a
  single unit are removed; categories differing only in capitals or spacing are merged; exact
  duplicate rows are removed (before splitting, so copies cannot leak into the test data).
- **Missing values:** rows without a target are dropped. Numeric: median. Categorical: most frequent.
- **Encoding and scaling:** one-hot (top 20 categories, rest grouped); standard scaling for numeric.
  All fitted inside the scikit-learn Pipeline, so test folds never influence preprocessing.
- **Split:** 80/20 holdout, seed 42, stratified for classification. 3-fold CV on the 80% only.
- **Models:** dummy (most frequent class or mean), logistic regression or ridge, random forest
  (50 trees, max depth 15, min 2 samples per leaf, at most 5,000 rows per tree; regression
  considers a third of the columns per split). Sized for 0.1 CPU. Classifiers use balanced class weights.
- **Metrics:** classification: macro F1 (primary), accuracy, balanced accuracy, ROC AUC for binary.
  Regression: RMSE (primary), MAE, R².
- **Winner:** best mean CV score on the primary metric. The test set is reported, never used to choose.
- **Explanations:** permutation importance on up to 2,000 test rows, 5 repeats, original columns,
  top 15. Plus the largest linear coefficients, labelled as associations, not causes.

## Warnings (thresholds are heuristics)
- **Possible leakage:** one column alone (depth-3 tree, CV) scores at least 0.98 macro F1 or R².
  Regression also: a numeric column's rank (Spearman) correlation with the target is 0.99 or more.
- **Weak improvement:** best macro F1 is under 1/classes + 0.05 (random guessing scores about
  1/classes), or RMSE is under 10% lower than the dummy's.
- **Too few rows:** under 200 rows with a target.
- **Class imbalance:** smallest class is below 40% of an equal share (binary: below 20%).
- **Duplicates removed:** any exact duplicate rows were dropped.
- **Time order ignored:** a date column exists, but the split is random.

## Accounts and data
- Passwords hashed with Argon2; a 7-day bearer token. Users see only their own reports.
- The uploaded file is deleted when the run ends, succeeds or not. Postgres keeps accounts, run
  status and the report (column names, statistics, scores; no raw rows).

## UI
An original design inspired by novation.be: large bold type, scroll animation, its colour mood,
full-width card and panel sections. English only. Desktop and mobile. Palette and fonts are agreed
from a screenshot before the styling phase.

## Acceptance criteria
- AC1: sign-up and login work; a wrong password and a duplicate email give clear errors.
- AC2: every run and report endpoint returns 401 without a token and 404 for another user's item.
- AC3: files over a limit, non-CSV, empty or unreadable files are rejected with the reason.
- AC4: each of the 4 samples (binary, multiclass, regression, leaky) produces a full report.
- AC5: each report shows data checks, 3 models with CV and test scores, winner and explanations.
- AC6: each warning has a test where it fires and one where it does not.
- AC7: the same file and target give the same scores twice.
- AC8: no uploaded file remains after a successful or failed run.
- AC9: a maximum-size file finishes on Render in under 2.5 minutes without running out of memory.
- AC10: a server restart mid-run shows the run as failed, not stuck.
- AC11: HTML download opens offline; the printed PDF has no clipped charts or text.
- AC12: all screens work at 360 px and 1440 px width; reduced-motion settings stop animation.
