# Recommendation Benchmark Report

Generated: 2025-11-14T19:12:01.811471+00:00

## Dataset
- **root**: C:\D\Projects\Others\us\fashion-backend\backend\train_input_r4dlgncq
- **num_users_train**: 1
- **num_items_train**: 7
- **num_interactions_train**: 29
- **num_users_eval**: 1

## Best Models
- **cf**: ALS
- **cb**: TFIDF
- **hybrid_blend**: cf=0.60|cb=0.40|pop=0.00
- **hybrid_blend_metrics**: {'ndcg@20': 0.0, 'recall@20': 0.0, 'mrr@20': 0.0, 'coverage': 1.0}
- **hybrid_mmr**: cf=0.60|cb=0.40|pop=0.00|mmr=0.20
- **hybrid_mmr_metrics**: {'ndcg@20': 0.0, 'recall@20': 0.0, 'mrr@20': 0.0, 'coverage': 1.0}

## Metrics (excerpt)
|    | family   | model                                       |   ndcg@20 |   recall@20 |   mrr@20 |   coverage |
|---:|:---------|:--------------------------------------------|----------:|------------:|---------:|-----------:|
|  0 | cf       | ALS                                         |         0 |           0 |        0 |          0 |
|  1 | cf       | BPR                                         |         0 |           0 |        0 |          1 |
|  2 | cb       | TFIDF                                       |         0 |           0 |        0 |          1 |
|  3 | cb       | Hashing                                     |         0 |           0 |        0 |          1 |
|  4 | cb       | TFIDF_Weighted                              |         0 |           0 |        0 |          1 |
|  5 | cb       | TFIDF_Phrase                                |         0 |           0 |        0 |          1 |
|  6 | cb       | BM25                                        |         0 |           0 |        0 |          0 |
|  7 | hybrid   | blend:cf=0.60|cb=0.40|pop=0.00              |         0 |           0 |        0 |          1 |
|  8 | hybrid   | blend:cf=0.60|cb=0.30|pop=0.10              |         0 |           0 |        0 |          1 |
|  9 | hybrid   | blend:cf=0.50|cb=0.40|pop=0.10              |         0 |           0 |        0 |          1 |
| 10 | hybrid   | blend_mmr:cf=0.60|cb=0.40|pop=0.00|mmr=0.20 |         0 |           0 |        0 |          1 |
| 11 | hybrid   | blend_mmr:cf=0.60|cb=0.40|pop=0.00|mmr=0.30 |         0 |           0 |        0 |          1 |
| 12 | hybrid   | blend_mmr:cf=0.60|cb=0.30|pop=0.10|mmr=0.20 |         0 |           0 |        0 |          1 |
| 13 | hybrid   | blend_mmr:cf=0.60|cb=0.30|pop=0.10|mmr=0.30 |         0 |           0 |        0 |          1 |
| 14 | hybrid   | blend_mmr:cf=0.50|cb=0.40|pop=0.10|mmr=0.20 |         0 |           0 |        0 |          1 |
| 15 | hybrid   | blend_mmr:cf=0.50|cb=0.40|pop=0.10|mmr=0.30 |         0 |           0 |        0 |          1 |