# Recommendation Benchmark Report

Generated: 2025-11-10T19:24:06.166417+00:00

## Dataset
- **root**: C:\D\Projects\Others\us\fashion-backend
- **num_users_train**: 30
- **num_items_train**: 25
- **num_interactions_train**: 709
- **num_users_eval**: 10

## Best Models
- **cf**: BPR
- **cb**: Hashing
- **hybrid_blend**: cf=0.60|cb=0.30|pop=0.10
- **hybrid_blend_metrics**: {'ndcg@20': 0.3940642414416032, 'recall@20': 0.9, 'mrr@20': 0.2648246606334842, 'coverage': 1.0}
- **hybrid_mmr**: cf=0.60|cb=0.30|pop=0.10|mmr=0.20
- **hybrid_mmr_metrics**: {'ndcg@20': 0.4614301916209489, 'recall@20': 0.9, 'mrr@20': 0.3379599567099567, 'coverage': 1.0}

## Metrics (excerpt)
|    | family   | model                                       |   ndcg@20 |   recall@20 |   mrr@20 |   coverage |
|---:|:---------|:--------------------------------------------|----------:|------------:|---------:|-----------:|
|  0 | cf       | ALS                                         |    0.1804 |         0.6 |   0.0694 |        0.8 |
|  1 | cf       | BPR                                         |    0.3695 |         0.9 |   0.2228 |        1   |
|  2 | cb       | TFIDF                                       |    0.2329 |         0.8 |   0.0876 |        1   |
|  3 | cb       | Hashing                                     |    0.2436 |         0.8 |   0.102  |        1   |
|  4 | cb       | TFIDF_Weighted                              |    0.2425 |         0.8 |   0.1011 |        1   |
|  5 | cb       | TFIDF_Phrase                                |    0.2399 |         0.8 |   0.0934 |        1   |
|  6 | cb       | BM25                                        |    0.2142 |         0.8 |   0.0678 |        1   |
|  7 | hybrid   | blend:cf=0.60|cb=0.40|pop=0.00              |    0.2436 |         0.8 |   0.102  |        1   |
|  8 | hybrid   | blend:cf=0.60|cb=0.30|pop=0.10              |    0.3941 |         0.9 |   0.2648 |        1   |
|  9 | hybrid   | blend:cf=0.50|cb=0.40|pop=0.10              |    0.3941 |         0.9 |   0.2648 |        1   |
| 10 | hybrid   | blend_mmr:cf=0.60|cb=0.40|pop=0.00|mmr=0.20 |    0.2325 |         0.8 |   0.0875 |        1   |
| 11 | hybrid   | blend_mmr:cf=0.60|cb=0.40|pop=0.00|mmr=0.30 |    0.2325 |         0.8 |   0.0875 |        1   |
| 12 | hybrid   | blend_mmr:cf=0.60|cb=0.30|pop=0.10|mmr=0.20 |    0.4614 |         0.9 |   0.338  |        1   |
| 13 | hybrid   | blend_mmr:cf=0.60|cb=0.30|pop=0.10|mmr=0.30 |    0.4614 |         0.9 |   0.338  |        1   |
| 14 | hybrid   | blend_mmr:cf=0.50|cb=0.40|pop=0.10|mmr=0.20 |    0.4614 |         0.9 |   0.338  |        1   |
| 15 | hybrid   | blend_mmr:cf=0.50|cb=0.40|pop=0.10|mmr=0.30 |    0.4614 |         0.9 |   0.338  |        1   |