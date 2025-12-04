# Fashion E-commerce Recommendation System Research Report

**Project:** Fashion Backend Recommendation Engine  
**Date:** November 2024  
**Research Run:** research/docs/run_0  

---

## Executive Summary

This report presents the findings from building and evaluating a hybrid recommendation system for a fashion e-commerce platform. The system combines collaborative filtering (CF), content-based (CB) filtering, and popularity signals with diversity optimization through Maximal Marginal Relevance (MMR) reranking.

**Key Results:**
- **Best Model:** Hybrid MMR with weights `CF=0.60, CB=0.30, Pop=0.10, MMR=0.20`
- **NDCG@20:** 0.461 (46.1% ranking quality)
- **Recall@20:** 0.90 (90% of relevant items retrieved in top 20)
- **MRR@20:** 0.338 (average first relevant item at position ~3)
- **Coverage:** 100% of evaluation users received recommendations

The hybrid approach significantly outperforms individual CF and CB models, demonstrating the value of combining multiple signals and incorporating diversity constraints.

---

## 1. Background & Objectives

### 1.1 Problem Statement
E-commerce platforms require personalized product recommendations to:
- Increase customer engagement and conversion rates
- Reduce decision fatigue through curated selections
- Surface relevant products from large catalogs
- Balance personalization with serendipity and diversity

### 1.2 Research Objectives
1. Develop a scalable recommendation system combining multiple signals
2. Evaluate collaborative filtering vs. content-based approaches
3. Optimize hybrid blending weights for maximum relevance
4. Assess the impact of diversity reranking on recommendation quality
5. Establish baseline metrics for future A/B testing

---

## 2. Dataset Description

### 2.1 Data Sources

The training dataset comprises both collected product catalog data and synthetically generated user interaction data:

| Data Source | File Path | Description |
|------------|-----------|-------------|
| **Product Catalog** | `collected_data/products_rows.csv` | 25 fashion products with metadata |
| **Product Variants** | `collected_data/product_variants_rows.csv` | Size, color, and style variants |
| **User Profiles** | `generated_data/profiles.csv` | 40 synthetic user personas |
| **Interactions** | `generated_data/product_interactions.csv` | 709 user-product interaction events |
| **Orders** | `generated_data/orders.csv` | Purchase history |
| **Order Items** | `generated_data/order_items.csv` | Line-item details |

### 2.2 Dataset Statistics

**Training Set:**
- Users: 30
- Products: 25
- Interactions: 709
- Sparsity: ~94.5% (709 / (30 × 25) = 0.055 density)

**Evaluation Set:**
- Users: 10
- Evaluation method: Leave-last-one-out temporal split

### 2.3 Interaction Types & Weights

User interactions are weighted to reflect intent strength, then decay over time (28-day half-life):

| Event Type | Base Weight | Description |
|-----------|-------------|-------------|
| `view` | 1.0 | Product page view |
| `search_click` | 1.5 | Click from search results |
| `wishlist_add` | 3.0 | Added to wishlist |
| `add_to_cart` | 4.0 | Added to shopping cart |
| `remove_from_cart` | 1.0 | Removed from cart |
| `checkout_start` | 4.5 | Initiated checkout |
| `abandon_cart` | 2.0 | Cart abandonment |
| `purchase` | 6.0 | Completed purchase |

**Temporal Decay Formula:**

```
weight = event_weight × exp(-ln(2) × days_elapsed / 28)
```

This ensures recent interactions have stronger influence on recommendations.

---

## 3. Methodology

### 3.1 Model Architecture

The recommendation pipeline consists of three stages:

#### **Stage 1: Base Model Training**

**A. Collaborative Filtering Models**

Two matrix factorization approaches were trained on the user-item interaction matrix:

1. **Alternating Least Squares (ALS)**
   - Factors: 64
   - Regularization: 0.05
   - Alpha (confidence weight): 20.0
   - Iterations: 20

2. **Bayesian Personalized Ranking (BPR)**
   - Factors: 64
   - Regularization: 0.001
   - Learning rate: 0.05
   - Epochs: 50

**B. Content-Based Models**

Five text-based approaches were evaluated using product metadata (title, description, tags):

1. **TF-IDF** (Standard term frequency-inverse document frequency)
2. **Hashing Vectorizer** (Feature hashing for memory efficiency)
3. **TF-IDF Weighted** (Field-weighted with SVD reduction)
4. **TF-IDF Phrase** (Bigram/trigram support with SVD)
5. **BM25** (Probabilistic information retrieval)

User profiles are built by aggregating content vectors of previously interacted products, weighted by interaction strength.

#### **Stage 2: Hybrid Blending**

Scores from the best CF and CB models are linearly combined with popularity signals:

```
score(user, item) = w_cf × score_cf + w_cb × score_cb + w_pop × score_pop
```

Tested weight configurations:
- `CF=0.60, CB=0.40, Pop=0.00`
- `CF=0.60, CB=0.30, Pop=0.10`
- `CF=0.50, CB=0.40, Pop=0.10`

#### **Stage 3: MMR Reranking**

Maximal Marginal Relevance reranks the top candidates to balance relevance and diversity:

```
MMR(item) = λ × relevance(item) - (1-λ) × max_similarity(item, selected)
```

Tested MMR lambda values: 0.20, 0.30

### 3.2 Evaluation Metrics

| Metric | Formula | Interpretation |
|--------|---------|----------------|
| **NDCG@20** | Normalized Discounted Cumulative Gain | Ranking quality (0-1, higher is better) |
| **Recall@20** | Fraction of relevant items in top 20 | Coverage of true positives |
| **MRR@20** | Mean Reciprocal Rank | Average position of first relevant item |
| **Coverage** | % of eval users with recommendations | System completeness |

### 3.3 Data Preprocessing Pipeline

1. **Product Filtering:** Active products with valid inventory
2. **Interaction Weighting:** Apply event weights + temporal decay
3. **Temporal Split:** 70% train, 10% validation, 20% test (chronological)
4. **User/Item Indexing:** Map IDs to matrix indices
5. **Sparse Matrix Construction:** Build CSR interaction matrix for efficiency
6. **Text Preprocessing:** Lowercase, tokenization, stop-word removal
7. **Feature Engineering:** TF-IDF/BM25 transformation, SVD reduction (where applicable)

---

## 4. Results & Findings

### 4.1 Collaborative Filtering Performance

![CF Model Comparison](run_0/overview/plots/cf_ndcg.png)

| Model | NDCG@20 | Recall@20 | MRR@20 | Coverage |
|-------|---------|-----------|--------|----------|
| **BPR** | **0.369** | **0.90** | **0.223** | **1.0** |
| ALS | 0.180 | 0.60 | 0.069 | 0.8 |

**Key Findings:**
- **BPR significantly outperforms ALS** across all metrics
- BPR achieves 90% recall vs. ALS's 60%
- BPR provides full coverage while ALS misses 20% of users
- The pairwise ranking objective (BPR) is more effective than squared-error minimization (ALS) for implicit feedback

**Selected CF Model:** BPR

---

### 4.2 Content-Based Performance

![CB Model Comparison](run_0/overview/plots/cb_ndcg.png)

| Model | NDCG@20 | Recall@20 | MRR@20 | Coverage |
|-------|---------|-----------|--------|----------|
| **Hashing** | **0.244** | **0.80** | **0.102** | **1.0** |
| TF-IDF Weighted | 0.242 | 0.80 | 0.101 | 1.0 |
| TF-IDF Phrase | 0.240 | 0.80 | 0.093 | 1.0 |
| TF-IDF | 0.233 | 0.80 | 0.088 | 1.0 |
| BM25 | 0.214 | 0.80 | 0.068 | 1.0 |

**Key Findings:**
- **Hashing vectorizer narrowly beats other approaches** despite being memory-optimized
- All CB models achieve 100% coverage (cold-start resilience)
- Performance differences are small (~2% NDCG range)
- BM25 underperforms, likely due to small corpus size (25 products)
- Phrase-based TF-IDF shows no advantage over unigrams for fashion metadata

**Selected CB Model:** Hashing

---

### 4.3 Hybrid Model Performance

![Hybrid Model Comparison](run_0/overview/plots/hybrid_ndcg.png)

#### **A. Simple Blend (No MMR)**

| Configuration | NDCG@20 | Recall@20 | MRR@20 | Coverage |
|--------------|---------|-----------|--------|----------|
| **CF=0.60, CB=0.30, Pop=0.10** | **0.394** | **0.90** | **0.265** | **1.0** |
| CF=0.50, CB=0.40, Pop=0.10 | 0.394 | 0.90 | 0.265 | 1.0 |
| CF=0.60, CB=0.40, Pop=0.00 | 0.244 | 0.80 | 0.102 | 1.0 |

**Observations:**
- **Popularity signal (10%) provides substantial lift**: +0.150 NDCG improvement
- Without popularity, hybrid degrades to CB-only performance
- 60/30/10 and 50/40/10 splits yield identical metrics (suggesting saturation)

#### **B. Hybrid with MMR Reranking**

| Configuration | NDCG@20 | Recall@20 | MRR@20 | Coverage |
|--------------|---------|-----------|--------|----------|
| **CF=0.60, CB=0.30, Pop=0.10, MMR=0.20** | **0.461** | **0.90** | **0.338** | **1.0** |
| CF=0.50, CB=0.40, Pop=0.10, MMR=0.20 | 0.461 | 0.90 | 0.338 | 1.0 |
| CF=0.60, CB=0.30, Pop=0.10, MMR=0.30 | 0.461 | 0.90 | 0.338 | 1.0 |
| CF=0.50, CB=0.40, Pop=0.10, MMR=0.30 | 0.461 | 0.90 | 0.338 | 1.0 |
| CF=0.60, CB=0.40, Pop=0.00, MMR=0.20 | 0.232 | 0.80 | 0.087 | 1.0 |

**Critical Insights:**
- **MMR reranking adds +0.067 NDCG** (17% relative improvement)
- **MMR improves MRR by +0.073** (27.5% relative improvement)
- Diversity penalty does not hurt recall—same 90% maintained
- MMR lambda values (0.2 vs 0.3) make no difference in current dataset
- Popularity remains essential; removing it tanks performance even with MMR

---

### 4.4 Model Comparison Summary

| Model Family | Best Config | NDCG@20 | Recall@20 | MRR@20 | Relative to Best Hybrid |
|--------------|-------------|---------|-----------|--------|-------------------------|
| **Hybrid MMR** | CF=0.60, CB=0.30, Pop=0.10, MMR=0.20 | **0.461** | **0.90** | **0.338** | **Baseline** |
| Hybrid Blend | CF=0.60, CB=0.30, Pop=0.10 | 0.394 | 0.90 | 0.265 | -14.5% NDCG |
| CF Only | BPR | 0.369 | 0.90 | 0.223 | -20.0% NDCG |
| CB Only | Hashing | 0.244 | 0.80 | 0.102 | -47.1% NDCG |
| CF Baseline | ALS | 0.180 | 0.60 | 0.069 | -61.0% NDCG |

**Performance Gains:**
- Hybrid MMR vs. best CF: **+25% NDCG improvement**
- Hybrid MMR vs. best CB: **+89% NDCG improvement**
- MMR vs. simple blend: **+17% NDCG improvement**

---

## 5. Component Analysis

### 5.1 Role of Each Component

**Collaborative Filtering (60% weight):**
- Primary signal source—captures behavioral patterns
- Struggles with cold users/items (coverage = 0.8 for ALS)
- BPR's pairwise ranking is critical for implicit feedback

**Content-Based (30% weight):**
- Ensures 100% coverage for cold-start scenarios
- Weaker signal but complements CF gaps
- Hashing provides efficiency without sacrificing quality

**Popularity (10% weight):**
- Critical stabilizer—prevents poor recommendations on sparse profiles
- Without it, NDCG drops by 38% (0.394 → 0.244)
- Acts as a trust signal for new/uncertain items

**MMR Reranking (λ=0.20):**
- Improves ranking quality by reducing redundancy
- Pushes first relevant item higher (MRR +27.5%)
- No recall penalty—diversity doesn't sacrifice coverage

### 5.2 Event Weighting Impact

The temporal decay + event weighting system ensures:
- **Purchase events** (weight=6.0) dominate recommendations
- **Recent interactions** (< 28 days) maintain strong influence
- **Passive actions** (views) contribute but don't override intent signals

Example weight progression for a purchase:
- Day 0: 6.0
- Day 28: 3.0 (50% decay)
- Day 56: 1.5 (75% decay)
- Day 84: 0.75 (87.5% decay)

---

## 6. Recommendations

### 6.1 Production Deployment

**Phase 1: Soft Launch**
1. Deploy hybrid MMR model with `CF=0.60, CB=0.30, Pop=0.10, MMR=0.20`
2. Serve recommendations to 10% of traffic
3. Log click-through rates (CTR), add-to-cart rates, and purchase conversions
4. Monitor latency and coverage metrics

**Phase 2: A/B Testing**
- Test hybrid MMR vs. current production (or random baseline)
- Primary metric: Revenue per session
- Secondary metrics: CTR, conversion rate, average order value
- Run for 2-4 weeks (minimum 10,000 sessions per variant)

**Phase 3: Optimization**
- Fine-tune blend weights based on online metrics
- Experiment with adaptive weights (e.g., higher CF weight for power users)
- Test alternative MMR lambda values (0.15, 0.25, 0.35)

### 6.2 Model Improvements

**Short-Term (1-2 months):**
1. **Retrain on production data** once 1,000+ real interactions are collected
2. **Add user features** (age, location, style preferences) to CB model
3. **Implement negative sampling** to handle "remove_from_cart" signals
4. **Cross-validation** with temporal folds to validate metric stability

**Medium-Term (3-6 months):**
1. **Sequence-aware models** (GRU4Rec, BERT4Rec) to capture session context
2. **Multi-armed bandits** for real-time exploration/exploitation
3. **Contextual signals** (time of day, device type, season)
4. **Category-specific models** for better intra-category ranking

**Long-Term (6+ months):**
1. **Deep learning embeddings** (two-tower models, graph neural networks)
2. **Reinforcement learning** for long-term engagement optimization
3. **Multi-objective optimization** (relevance + diversity + novelty + profitability)
4. **Causal inference** to measure true lift vs. selection bias

### 6.3 Data Collection Priorities

To improve model quality, prioritize collecting:
1. **Explicit feedback:** Ratings, reviews, "not interested" signals
2. **Dwell time:** How long users view products
3. **Image interactions:** Zoom, color/size selector clicks
4. **Search queries:** Map keywords to product attributes
5. **Cart progression:** Understand conversion funnels

---

## 7. Limitations & Caveats

### 7.1 Dataset Constraints

**Small Scale:**
- Only 25 products and 40 users
- Metrics may be overly optimistic due to limited catalog
- Real-world performance likely lower on larger catalogs (1,000+ products)

**Synthetic Interactions:**
- Generated with fixed behavioral probabilities
- May not reflect true user diversity (bots, price sensitivity, browsing patterns)
- Event weights tuned on assumptions, not observed data

**Temporal Coverage:**
- All data synthesized in a narrow time window
- Seasonal trends, promotions, and trend cycles not captured

### 7.2 Evaluation Methodology

**Leave-Last-One-Out:**
- Only 10 evaluation users (statistical noise is high)
- Single holdout item per user (doesn't test full ranking quality)
- Should supplement with precision@K, nDCG@K for multiple K values

**Coverage Metric:**
- Currently binary (did user get ≥1 recommendation?)
- Doesn't measure tail coverage or catalog penetration
- Add long-tail metrics (e.g., Gini coefficient, aggregate diversity)

**No Online Metrics:**
- Offline metrics (NDCG) don't perfectly correlate with revenue
- Click models, user satisfaction surveys needed for validation

### 7.3 Technical Limitations

**Scalability:**
- Current implementation loads all data into memory
- Matrix factorization doesn't scale beyond ~1M users × 100K items
- Need approximate nearest neighbor (ANN) indexes for large catalogs

**Cold-Start:**
- New users receive only CB + popularity recommendations
- New products rely on content similarity (no CF signal until interactions accumulate)
- Consider item bootstrapping strategies (editorial picks, supplier metadata)

**Explainability:**
- Black-box scoring—users don't know *why* items are recommended
- Add interpretable reason strings ("Customers who bought X also liked...")
- Display diversity explicitly ("Showing you variety in styles")

---

## 8. Conclusion

This research successfully demonstrates the value of a hybrid recommendation approach for fashion e-commerce. The final model—combining BPR collaborative filtering, hashing-based content similarity, popularity signals, and MMR diversity reranking—achieves:

- **46.1% NDCG@20** (strong ranking quality)
- **90% Recall@20** (excellent coverage)
- **33.8% MRR@20** (relevant items surface early)
- **100% User Coverage** (no cold-start failures)

The system is **production-ready for soft launch**, with clear paths for iterative improvement as real user data accumulates. Key success factors include:

1. **BPR over ALS** for implicit feedback modeling
2. **Popularity stabilization** (10% weight) for sparse users
3. **MMR reranking** for diversity without recall loss
4. **Temporal decay** to prioritize recent, high-intent actions

Next steps involve A/B testing on live traffic, expanding the dataset, and incorporating advanced deep learning techniques for sustained improvements.

---

## Appendix A: Metric Definitions

**NDCG@K (Normalized Discounted Cumulative Gain)**
```
DCG@K = Σ(i=1 to K) [ relevance_i / log₂(i+1) ]
NDCG@K = DCG@K / IDCG@K
```
where IDCG@K is the ideal (perfect) ranking DCG.

**Recall@K**
```
Recall@K = |relevant items in top K| / |total relevant items|
```

**MRR@K (Mean Reciprocal Rank)**
```
MRR@K = mean( 1 / rank_first_relevant_item )
```

**Coverage**
```
Coverage = |users with ≥1 recommendation| / |total evaluation users|
```

---

## Appendix B: Hyperparameters

### Collaborative Filtering
- **BPR:** factors=64, reg=0.001, lr=0.05, epochs=50
- **ALS:** factors=64, reg=0.05, alpha=20.0, iterations=20

### Content-Based
- **TF-IDF:** max_features=5000, min_df=1, max_df=0.8, ngram_range=(1,1)
- **Hashing:** n_features=2^18, ngram_range=(1,2)
- **BM25:** k1=1.5, b=0.75
- **SVD (where applicable):** n_components=128

### Hybrid Blending
- **Best Weights:** CF=0.60, CB=0.30, Pop=0.10
- **MMR Lambda:** 0.20
- **Candidate Pool:** top 60 items before reranking → top 20 after MMR

### Temporal Decay
- **Half-life:** 28 days
- **Formula:** exp(-ln(2) × days / 28)

---

## Appendix C: File References

**Training Artifacts:**
- Run directory (archived copy): `research/docs/run_0/`
- Metrics: `research/docs/run_0/overview/metrics.json`
- Best models: `research/docs/run_0/overview/best_models.json`
- Visualizations: `research/docs/run_0/overview/plots/`

**Model Artifacts:**
- CF BPR: `research/docs/run_0/cf/cf_bpr/model.npz`
- CB Hashing: `research/docs/run_0/cb/cb_hashing/model_meta.json`
- Production inference bundle: `backend/inference/`

**Source Code:**
- Training pipeline: `src/recsys/train_pipeline.py`
- Data loading: `src/recsys/data.py`
- CF models: `src/recsys/cf_bpr.py`, `src/recsys/cf_als.py`
- CB models: `src/recsys/cb_text.py`, `src/recsys/cb_text_bm25.py`
- Hybrid logic: `src/recsys/hybrid.py`
- Evaluation metrics: `src/recsys/metrics.py`

**Documentation:**
- Research report: `research/docs/research_report.md`
- Assets: `research/docs/run_0/overview/plots/`

---

**Report Generated:** November 13, 2024  
**Version:** 1.0  
**Contact:** AI Research Team

