# Implementation Guide: Recommendation System

**Technical Reference for Development Team**

---

## Quick Start

### Running the Training Pipeline

```bash
# Always ensure the backend package is on PYTHONPATH
export PYTHONPATH=backend  # PowerShell: $env:PYTHONPATH = "backend"

# Train all models and generate a new run directory (backend/artifacts/run_*)
python backend/scripts/train_recsys.py \
  --k 20

# Inspect recommendations for a user against a specific run
python backend/scripts/inspect_recommendations.py \
  --user-id <USER_ID> \
  --limit 12 \
  --data-root research \
  --artifacts-dir research/artifacts/run_0

# Inspect recommendations for a product
python backend/scripts/inspect_recommendations.py \
  --product-id <PRODUCT_ID> \
  --limit 12 \
  --data-root research \
  --artifacts-dir research/artifacts/run_0 \
  --plot output.png
```

### Promoting a Run to the Inference Bundle

Training with `backend/scripts/train_recsys.py` automatically promotes the latest run into `backend/inference/` (unless you pass `--no-promote`).

To seed the API from a frozen bundle such as `backend/run_0`, set the environment (or `backend/.env`):

```bash
SEED_INFERENCE_RUN=backend/run_0
SEED_INFERENCE_RUN_ENABLED=true
```

When FastAPI starts it copies that bundle into `backend/inference/`. If you need to run the copy manually:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python - <<'PY'
from pathlib import Path
from app.inference_utils import promote_run_to_inference
promote_run_to_inference(Path("backend/run_0"), Path("backend/inference"))
PY
```

The backend reads `backend/inference/` on startup, so once the files above are copied you can restart the API to serve the updated hybrid model.

### API Integration

The recommendation system is already integrated into the FastAPI backend:

```python
from app.data_store import DataStore
from app.recommender import HybridRecommender
from app.settings import Settings

# Initialize
settings = Settings()
store = DataStore(settings=settings)
recommender = HybridRecommender(Path(settings.artifacts_run_dir), store)
store.set_recommender(recommender)

# Get recommendations
recs = store.get_user_recommendations(user_id="<UUID>", limit=12)
```

**API Endpoints:**
- `GET /api/recommendations/{user_id}` - User recommendations
- `GET /api/products/{product_id}/recommendations` - Similar products

---

## System Architecture

### Data Flow

```
┌─────────────────┐
│ User Interactions│
│   (CSV/Supabase)│
└────────┬────────┘
         │
         ▼
┌─────────────────┐      ┌──────────────┐
│ Event Weighting │────▶ │ Training     │
│ & Decay         │      │ Pipeline     │
└─────────────────┘      └──────┬───────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
              ┌─────▼─────┐         ┌──────▼──────┐
              │    CF      │         │     CB      │
              │  (BPR)     │         │  (Hashing)  │
              └─────┬─────┘         └──────┬──────┘
                    │                       │
                    └──────────┬────────────┘
                               │
                        ┌──────▼──────┐
                        │   Hybrid    │
                        │   Blending  │
                        └──────┬──────┘
                               │
                        ┌──────▼──────┐
                        │     MMR     │
                        │  Reranking  │
                        └──────┬──────┘
                               │
                        ┌──────▼──────┐
                        │ Top-K Recs  │
                        └─────────────┘
```

### Component Responsibilities

| Component | File Path | Purpose |
|-----------|-----------|---------|
| **Data Loading** | `backend/app/recsys/data.py` | Load & preprocess CSV files |
| **CF Models** | `backend/app/recsys/cf_bpr.py`, `backend/app/recsys/cf_als.py` | Matrix factorization |
| **CB Models** | `backend/app/recsys/cb_text.py`, `backend/app/recsys/cb_text_bm25.py` | Text similarity |
| **Hybrid Logic** | `backend/app/recsys/hybrid.py` | Score blending & MMR |
| **Metrics** | `backend/app/recsys/metrics.py` | NDCG, Recall, MRR |
| **Pipeline** | `backend/app/recsys/train_pipeline.py` | Orchestration & evaluation |
| **Serving** | `backend/app/recommender.py` | Production inference |
| **API** | `backend/app/main.py` | FastAPI routes |

---

## Configuration

### Event Weights

- Adjust production defaults in `backend/app/data_store.py` and `backend/app/recsys/data.py`.
- Mirror any research-side tweaks in `research/src/recsys/data.py` to keep experiments aligned.

```python
EVENT_WEIGHTS = {
    "view": 1.0,
    "search_click": 1.5,
    "wishlist_add": 3.0,
    "add_to_cart": 4.0,
    "remove_from_cart": 1.0,
    "checkout_start": 4.5,
    "abandon_cart": 2.0,
    "purchase": 6.0,
}

HALF_LIFE_DAYS = 28  # Temporal decay parameter
```

### Hyperparameters

**Best Configuration (from run_0):**

```python
# CF Model: BPR
BPR_PARAMS = {
    "factors": 64,
    "regularization": 0.001,
    "learning_rate": 0.05,
    "epochs": 50,
}

# CB Model: Hashing
HASHING_PARAMS = {
    "n_features": 2**18,
    "ngram_range": (1, 2),
}

# Hybrid Blending
BLEND_WEIGHTS = {
    "w_cf": 0.60,
    "w_cb": 0.30,
    "w_pop": 0.10,
}

# MMR Reranking
MMR_LAMBDA = 0.20  # 0 = relevance only, 1 = diversity only
```

### Evaluation Settings

```python
# Training/Validation/Test split (temporal)
TRAIN_RATIO = 0.7
VAL_RATIO = 0.1
TEST_RATIO = 0.2  # Remaining

# Evaluation cutoff
K = 20

# Metrics to compute
METRICS = ["ndcg@20", "recall@20", "mrr@20", "coverage"]
```

---

## Model Artifacts

### Directory Structure

```
research/artifacts/
├── run_0/                       # Latest evaluation run (original output)
│   ├── overview/
│   │   ├── best_models.json     # Selected models
│   │   ├── metrics.json         # All evaluation results
│   │   ├── metrics.csv          # Tabular metrics
│   │   ├── report.md            # Auto-generated summary
│   │   └── plots/
│   │       ├── cf_ndcg.png
│   │       ├── cb_ndcg.png
│   │       └── hybrid_ndcg.png
│   ├── cf/
│   │   ├── cf_bpr/
│   │   │   └── model.npz        # User/item factors
│   │   └── cf_als/
│   │       └── model.npz
│   ├── cb/
│   │   ├── cb_hashing/
│   │   │   └── model_meta.json  # Hashing config
│   │   ├── cb_tfidf/
│   │   │   └── model.joblib     # Vectorizer + matrix
│   │   └── ...
│   └── hybrid/
│       └── hybrid_blend_mmr_*/
│           └── metrics.json
backend/inference/               # Production inference bundle
    ├── overview/
    │   └── best_models.json
    └── cf/
        └── cf_bpr/
            └── model.npz

# Documentation Snapshot
research/docs/
└── run_0/                       # Read-only copy of the evaluation run for documentation
```

### Loading Models in Production

```python
import json
import numpy as np
from pathlib import Path

# Load best model config from production bundle
artifact_dir = Path("backend/inference")
best_models = json.loads((artifact_dir / "overview/best_models.json").read_text())

# Load CF model
cf_model_path = artifact_dir / "cf/cf_bpr/model.npz"
data = np.load(cf_model_path, allow_pickle=True)
user_factors = data["user_factors"]
item_factors = data["item_factors"]
user_ids = data["user_ids"]
item_ids = data["item_ids"]

# Generate recommendations
user_idx = user_index[user_id]
scores = user_factors[user_idx] @ item_factors.T
top_k_indices = np.argsort(scores)[-20:][::-1]
recommended_items = [item_ids[i] for i in top_k_indices]
```

---

## Data Schema

### Product Interactions

```csv
id,user_id,product_id,interaction_type,session_id,metadata,created_at
uuid,uuid,uuid,string,string,json,timestamp
```

**Interaction Types:**
- `view` - Product page view
- `search_click` - Click from search
- `wishlist_add` - Added to wishlist
- `add_to_cart` - Added to cart
- `remove_from_cart` - Removed from cart
- `checkout_start` - Checkout initiated
- `purchase` - Order completed

### Products

```csv
id,name,slug,description,short_description,price,category_id,tags,images,is_active
uuid,string,string,text,text,float,uuid,json_array,json_array,bool
```

### Profiles

```csv
id,display_name,avatar_url,phone,shipping_address,styles,created_at
uuid,string,url,string,json,json_array,timestamp
```

---

## Performance Optimization

### Inference Latency

Current performance (on test hardware):
- User recommendations: ~15ms (cold user)
- User recommendations: ~5ms (cached user)
- Product recommendations: ~8ms

**Optimization Strategies:**

1. **Precompute item-item similarities** (CB model)
   ```python
   # One-time computation
   item_sims = cosine_similarity(item_matrix)
   # Fast lookup at inference
   similar_items = item_sims[product_idx].argsort()[-20:]
   ```

2. **Cache user vectors** (CF model)
   ```python
   # Redis or in-memory cache
   user_vector = user_factors[user_idx]  # Cache this
   # Recompute only when new interactions arrive
   ```

3. **Approximate nearest neighbors** for large catalogs
   ```python
   from annoy import AnnoyIndex
   index = AnnoyIndex(n_factors, 'angular')
   # Add all item vectors, then query in O(log n)
   ```

### Scalability Thresholds

| Catalog Size | Approach | Expected Latency |
|--------------|----------|------------------|
| < 1,000 items | Exact dot products | < 10ms |
| 1K - 10K items | Cached similarities | < 20ms |
| 10K - 100K items | ANN (Annoy/FAISS) | < 50ms |
| > 100K items | Distributed serving | < 100ms |

---

## Monitoring & Logging

### Key Metrics to Track

**Offline (Batch Evaluation):**
- NDCG@20, Recall@20, MRR@20
- Coverage (% users receiving recs)
- Tail coverage (% catalog recommended at least once)
- Diversity (intra-list similarity)

**Online (Production):**
- **Click-through rate (CTR):** Clicks / Impressions
- **Conversion rate:** Purchases / Clicks
- **Revenue per recommendation:** Total revenue / Sessions with recs
- **Latency:** p50, p95, p99 response times
- **Availability:** % successful requests

### Logging Recommendations

```python
import logging

logger.info({
    "event": "recommendation_served",
    "user_id": user_id,
    "product_ids": [item.product_id for item in recs],
    "scores": [item.score for item in recs],
    "sources": [item.source for item in recs],
    "latency_ms": elapsed_time,
    "timestamp": datetime.utcnow().isoformat(),
})
```

### A/B Test Instrumentation

```python
import hashlib

def assign_variant(user_id: str) -> str:
    """Deterministic variant assignment"""
    hash_val = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
    return "treatment" if hash_val % 100 < 50 else "control"

# In recommendation endpoint
variant = assign_variant(user_id)
if variant == "treatment":
    recs = recommender.recommend_for_user(user_id)
else:
    recs = get_baseline_recommendations(user_id)

logger.info({"event": "ab_test_assignment", "user_id": user_id, "variant": variant})
```

---

## Testing

### Unit Tests

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_recommender.py

# Run with coverage
pytest --cov=src tests/
```

### Integration Tests

```python
# Test end-to-end recommendation flow
def test_recommendation_flow():
    store = DataStore(settings=Settings())
    recommender = HybridRecommender(Path("backend/inference"), store)
    store.set_recommender(recommender)
    
    # Test user recommendations
    recs = store.get_user_recommendations("test-user-id", limit=12)
    assert len(recs.items) > 0
    assert all(item.product is not None for item in recs.items)
    
    # Test product recommendations
    prod_recs = store.get_product_recommendations("test-product-id", limit=12)
    assert len(prod_recs.items) > 0
```

### Smoke Test

```bash
# Quick sanity check after deployment
python -c "
from app.data_store import DataStore
from app.settings import Settings
store = DataStore(Settings())
print('DataStore loaded:', len(store.product_map), 'products')
print('Trending:', store.trending_product_ids[:5])
"
```

---

## Troubleshooting

### Common Issues

**Problem:** "FileNotFoundError: Missing best_models.json"
- **Cause:** Artifacts not generated or wrong path
- **Fix:** Run training pipeline: `python -m src.recsys.train_pipeline --artifact-dir artifacts`

**Problem:** "All recommendations are the same"
- **Cause:** MMR diversity disabled or lambda=0
- **Fix:** Ensure MMR lambda > 0 in hybrid config

**Problem:** "No recommendations for new users"
- **Cause:** CF model requires interaction history
- **Fix:** System automatically falls back to CB + popularity (working as intended)

**Problem:** "Slow inference (>100ms)"
- **Cause:** Large catalog or inefficient scoring
- **Fix:** Implement ANN indexing or precompute top-N candidates

### Debug Mode

```python
# Enable detailed logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Inspect recommendation sources
debug_recs = store.debug_user_recommendations(user_id, limit=20)
for item in debug_recs.items:
    print(f"{item.product_id}: {item.source} (score={item.score}, reason={item.reason})")
```

---

## Retraining Workflow

### Scheduled Retraining (Monthly)

```bash
#!/bin/bash
# cron job: 0 2 1 * * /path/to/retrain.sh

cd /path/to/fashion-backend

# Pull latest data from Supabase (or regenerate synthetic)
# (replace with your actual data sync command or pipeline)
# python backend/scripts/fetch_latest_data.py

# Train models
python -m src.recsys.train_pipeline \
  --data-root . \
  --artifact-dir artifacts \
  --k 20

# Backup old models
mv artifacts/latest artifacts/backup_$(date +%Y%m%d)

# Promote new models
latest_run=$(ls -td artifacts/run_* | head -1)
ln -sf $latest_run artifacts/latest

# Restart API server to load new models
systemctl restart fashion-api

# Send notification
echo "Retraining completed: $latest_run" | mail -s "Rec System Update" team@example.com
```

### Evaluation Checklist

Before promoting new models to production:

- [ ] NDCG@20 ≥ 0.40 (or within 10% of previous)
- [ ] Recall@20 ≥ 0.85
- [ ] Coverage = 100%
- [ ] No error logs during training
- [ ] Smoke test passes on staging
- [ ] Artifacts size < 500 MB

---

## Advanced Topics

### Multi-Objective Optimization

```python
# Balance multiple goals
def hybrid_score(relevance, diversity, profitability, recency):
    return (
        0.50 * relevance +
        0.20 * diversity +
        0.20 * profitability +
        0.10 * recency
    )
```

### Contextual Bandits

```python
# Exploration-exploitation for cold-start
import random

def epsilon_greedy(user_id, epsilon=0.1):
    if random.random() < epsilon:
        return random_recommendations()  # Explore
    else:
        return model_recommendations(user_id)  # Exploit
```

### Session-Based Recommendations

```python
# Use recent session events, not just historical
def get_session_recommendations(session_id, last_N=5):
    recent_views = get_recent_session_items(session_id, limit=last_N)
    # Aggregate CB scores for recent items
    session_profile = build_session_profile(recent_views)
    return content_model.recommend(session_profile)
```

---

## References

- **Research Report:** [docs/research_report.md](research_report.md)
- **Executive Summary:** [docs/executive_summary.md](executive_summary.md)
- **Artifacts:** `research/artifacts/run_0/`
- **API Docs:** `http://localhost:8000/docs` (when server running)

---

**Last Updated:** November 13, 2024  
**Maintainer:** AI Research Team

