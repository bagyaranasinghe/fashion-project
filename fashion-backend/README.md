## Synthetic data generator

This project includes a script to generate anonymized user journeys for the fashion catalog.

### Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH="backend"
.\.venv\Scripts\python .\backend\src\generate_data.py
```

Outputs are written to `generated_data/` as CSV files matching the schema:
- `profiles.csv`
- `product_interactions.csv`
- `wishlist_items.csv`
- `cart_items.csv`
- `orders.csv`
- `order_items.csv`

Notes:
- 30 anonymized profiles are created with consistent personas (age, gender, style affinities).
- Journeys simulate realistic search → view → wishlist/cart → checkout behavior with cross-gender browsing allowed but not dominant.
- Timestamps span recent weeks for temporal variety.

### FastAPI backend

A FastAPI service exposes recommendation data sourced from Supabase.

Project structure (high level):

- `backend/` – FastAPI application code (`app/`), scripts, tests, and the `inference/` bundle used by the API.
- `research/` – notebooks, reports, and archived training artifacts (`docs/run_0/`).
- `artifacts/` – historical training runs (kept for reproducibility); new runs still land here by default.
- `generated_data/`, `collected_data/` – CSV exports used for offline training and analysis.

1. Ensure Python 3.10+ is available and install dependencies (see quick start above).
2. Provide Supabase credentials via environment variables. Create `backend/.env` containing:
   ```bash
   SUPABASE_URL=https://ewebogkmqavqoxloyefq.supabase.co
   SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV3ZWJvZ2ttcWF2cW94bG95ZWZxIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTE4NzUyODUsImV4cCI6MjA2NzQ1MTI4NX0.9wLHroNoDCb1661wXntfIH6h3plNDrN5zLLdpyd3wV0
   SUPABASE_SERVICE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV3ZWJvZ2ttcWF2cW94bG95ZWZxIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc1MTg3NTI4NSwiZXhwIjoyMDY3NDUxMjg1fQ.3IY6xQMj-7fLb1HNar56gyuN5ChZ2uGJbEUJiJ3pjL4
   API_HOST=0.0.0.0
   API_PORT=9002
   API_RELOAD=true
   ARTIFACTS_RUN_DIR=backend/inference
   HYBRID_MMR_LAMBDA=0.2
   ```
3. Launch the API (runs on port `9002` by default):
   ```powershell
   $env:PYTHONPATH="backend"
   .\.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 9002 --reload
   ```

#### Model training & artifacts

- Run a full evaluation/training cycle (writes artifacts to `backend/artifacts/run_N/`):
  ```powershell
  $env:PYTHONPATH="backend"
  .\.venv\Scripts\python backend\scripts\train_recsys.py --k 20
  ```
- Configure `SEED_INFERENCE_RUN` (for example `run_0`) and toggle `SEED_INFERENCE_RUN_ENABLED=true|false` to control whether the backend seeds `backend/inference/` from that bundle at startup.
- Inspect generated recommendations for any user or product (prints a table, optional score plot):
  ```powershell
  $env:PYTHONPATH="backend"
  .\.venv\Scripts\python backend\scripts\inspect_recommendations.py --user-id <PROFILE_ID> --limit 10 --skip-supabase --data-root research --plot outputs\user.png
  ```
- The latest archived run (`research/artifacts/run_0/`) contains:
  - `overview/` → dataset summary, metrics tables (`metrics.json/.csv`), plots, and Markdown report
  - `cf/cf_bpr/` → best collaborative filtering model (`model.npz`, metrics chart, notes)
  - `cb/cb_hashing/` (and other CB contenders) → serialized vectorizers or metadata + metrics
  - `hybrid/` → evaluation metrics for weighted blends and MMR variants
- The command above downloads the latest Supabase snapshot into `backend/data_snapshot/`, trains new models into `backend/artifacts/run_*`, and (by default) promotes the most recent run into `backend/inference/`.
- A documentation snapshot lives at `research/docs/run_0/` with the same contents for easy browsing without touching the training artifacts.
- FastAPI loads artifacts from `ARTIFACTS_RUN_DIR` at startup; the default (`backend/inference/`) contains the promoted production bundle. Point the env var at a different run when testing new models.
- The training script reads Supabase credentials from `backend/.env` (or from the environment). Ensure they are set before scheduling automated runs.

To customise behaviour:

- `--data-root` – alternate location for the CSV snapshot (default `backend/data_snapshot/`).
- `--artifact-dir` – alternate location for run directories (default `backend/artifacts/`).
- `--no-promote` – skip copying results into `backend/inference/`.
- Any additional arguments after `--extra-args` are forwarded to `app.recsys.train_pipeline`.

Synthetic CSV exports are stored under `research/generated_data/` and `research/collected_data/`. Pass `--data-root research` (or set `DATA_ROOT=research`) when running scripts that rely on the offline datasets.

Key endpoints:
- `GET /health` → service status
- `GET /profiles/{profile_id}/recommendations` → personalized product recommendations for a shopper
- `GET /products/{product_id}/recommendations` → companion products frequently co-engaged with the target item
- `POST /cache/refresh` → refresh cached Supabase snapshots
- `GET /debug/users/{profile_id}` / `GET /debug/products/{product_id}` → inspect raw scores, sources (cf vs. fallback), and reasons for the returned items

CORS is open to all origins so the frontend at port 9001 and other clients can call the API directly.