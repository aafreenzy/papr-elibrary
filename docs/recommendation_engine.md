# Hybrid Book Recommendation Engine & Offline Evaluation

**Implementation:** `recommendations/engine.py`, `recommendations/evaluation.py`

---

## 1. Architecture Overview
The recommendation engine avoids random selection and combines two complementary signals:
1. **Content-Based Filtering (`ContentBasedRecommender`)**
2. **User-Based Collaborative Filtering (`CollaborativeFilteringRecommender`)**
3. **Hybrid Blender (`HybridRecommender`)** with deterministic cold-start fallbacks and explainable reasons.

---

## 2. Scoring Formula & Normalization

### 2.1 Content-Based Score ($S_{cb}$)
- Each book is represented as a cleaned text document combining `title` (2× weight), `authors`, `categories` (2× weight), `language`, and `description`.
- `TfidfVectorizer(stop_words='english', ngram_range=(1, 2), max_features=5000)` converts the catalogue into a sparse TF-IDF matrix.
- For a user $u$, a weighted user-profile vector $\mathbf{p}_u$ is built from:
  - Books rated $\ge 3$ with weight $\frac{r - 2}{3} \in [0.33, 1.0]$
  - Books marked `currently_reading` (weight `0.50`)
  - Selected `UserInterests` category names transformed into TF-IDF space (weight `1.25`)
- Cosine similarity $\cos(\mathbf{p}_u, \mathbf{v}_b)$ is min-max normalized across candidates to $S_{cb}(u, b) \in [0.0, 1.0]$.

### 2.2 Collaborative Filtering Score ($S_{cf}$)
- Builds a sparse user–book rating matrix $R$ from approved ratings (or strictly from `train_df` during evaluation).
- Activated only when user $u$ has $\ge 2$ ratings (`REC_MIN_USER_RATINGS_FOR_CF`) and at least one peer with positive similarity.
- Computes mean-centered cosine similarity $\text{sim}(u, v)$ between user $u$ and peers $v$.
  - **Sparse small-sample safeguard:** If per-user mean-centering yields no positive peers (e.g., all co-rated items have uniform 5-star ratings with zero variance), falls back to neutral-midpoint centering ($r - 3.0$).
- Predicted rating:
  $$\hat{r}_{u,b} = \bar{r}_u + \frac{\sum_{v \in N(u,b)} \text{sim}(u,v)\,(r_{v,b} - \bar{r}_v)}{\sum_{v \in N(u,b)} |\text{sim}(u,v)|}$$
- Normalized to $[0.0, 1.0]$ via $S_{cf}(u, b) = \text{clip}\left(\frac{\hat{r}_{u,b} - 1}{4}, 0, 1\right)$.

### 2.3 Hybrid Weighted Score & Cold-Start Rules
- **Active Hybrid Mode** (when CF is active and peer ratings exist for candidate $b$):
  $$\text{Hybrid}(u, b) = 0.60 \cdot S_{cb}(u, b) + 0.40 \cdot S_{cf}(u, b)$$
  Weights are configurable via `REC_WEIGHT_CONTENT` and `REC_WEIGHT_COLLABORATIVE`.
- **Cold-Start Content Fallback** (new user with 0–1 ratings or no peer overlap, but with `UserInterests` or reading history):
  $$\text{Hybrid}(u, b) = 0.85 \cdot S_{cb}(u, b) + 0.15 \cdot S_{\text{pop}}(b)$$
  where $S_{\text{pop}}(b)$ is a Bayesian-smoothed popularity score.
- **Pure Cold-Start Fallback** (brand-new user with zero ratings and zero interests):
  $$\text{Hybrid}(u, b) = S_{\text{pop}}(b)$$
- **Eligibility Filtering:** Books already rated by $u$, marked `completed` in `ReadingHistory`, or flagged `is_available=False` are excluded.
- **Explainability:** Each recommendation includes a human-readable `reason` matching the exact active signals and persisted in `recommendation_logs`.

---

## 3. Offline Evaluation Results (Stage 19)
Executed via `python manage.py evaluate_recommendations --k 5` using a leakage-free per-user holdout split (relevant items: `rating >= 4`):

| Metric | Value (`K = 5`) | Meaning |
|---|---|---|
| Evaluated Users | `5` | Seeded reader accounts with $\ge 3$ ratings |
| `Precision@5` | `0.1600` | Fraction of top-5 recommendations matching held-out relevant books |
| `Recall@5` | `0.8000` | Fraction of held-out relevant books recovered in top 5 |
| `F1@5` | `0.2667` | Harmonic mean of Precision@5 and Recall@5 |
| `NDCG@5` | `0.7262` | Rank-discounted relevance quality in top 5 |
| `Coverage` | `0.8333` | Fraction of catalogue books recommended across users |
| `Diversity` | `0.9404` | Mean intra-list pairwise dissimilarity ($1 - \text{TF-IDF cosine}$) |

### Limitations
1. Offline holdout metrics evaluate historical rating reconstruction on a small seeded dataset (`18` books, `18` ratings) and **are not proof of live user satisfaction**.
2. Content-based scoring relies on available metadata richness (descriptions, categories, authors).
3. Collaborative filtering quality improves as more users rate overlapping titles.
