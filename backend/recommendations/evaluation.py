"""
Stage 19: Offline Recommendation Quality Evaluation.

Implements leakage-free train/test splitting of user ratings and computes:
- Precision@K
- Recall@K
- F1-score@K
- NDCG@K
- Catalogue Coverage
- Intra-List Diversity (1 - mean pairwise TF-IDF cosine similarity)

Note: Offline metrics estimate ranking performance on held-out historical interactions
and do not directly measure live user satisfaction.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from django.contrib.auth import get_user_model
from sklearn.metrics.pairwise import cosine_similarity

from library.models import Book
from reviews.models import Rating
from .engine import ContentBasedRecommender, HybridRecommender

User = get_user_model()


@dataclass
class EvaluationReport:
    k: int
    evaluated_users: int
    precision_at_k: float
    recall_at_k: float
    f1_at_k: float
    ndcg_at_k: float
    coverage: float
    diversity: float
    note: str = (
        'Offline metrics evaluate historical held-out rating prediction and '
        'do not constitute proof of live user satisfaction.'
    )


class RecommenderEvaluator:
    """Evaluates HybridRecommender using strict per-user holdout splits without data leakage."""

    def __init__(self, k: int = 5, relevance_threshold: int = 4, min_ratings_per_user: int = 3):
        self.k = max(1, k)
        self.relevance_threshold = relevance_threshold
        self.min_ratings_per_user = max(2, min_ratings_per_user)

    def train_test_split(self, ratings_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        Splits each eligible user's ratings deterministically:
        holds out ~30% (at least 1 relevant item if available) into test_df,
        keeping remaining rows in train_df.
        """
        if ratings_df is None or ratings_df.empty:
            empty = pd.DataFrame(columns=['user_id', 'book_id', 'rating'])
            return empty, empty

        train_rows = []
        test_rows = []

        for _, group in ratings_df.sort_values(['user_id', 'book_id']).groupby('user_id'):
            rows = group.to_dict('records')
            if len(rows) < self.min_ratings_per_user:
                train_rows.extend(rows)
                continue

            n_test = max(1, int(round(len(rows) * 0.30)))
            # Prefer holding out at least one relevant item while keeping >= 2 in train
            relevant = [r for r in rows if r['rating'] >= self.relevance_threshold]
            non_relevant = [r for r in rows if r['rating'] < self.relevance_threshold]
            if relevant and len(rows) - n_test >= 2:
                held = relevant[-n_test:] if len(relevant) >= n_test else (relevant + non_relevant)[:n_test]
                held_keys = {(r['user_id'], r['book_id']) for r in held}
                for r in rows:
                    if (r['user_id'], r['book_id']) in held_keys:
                        test_rows.append(r)
                    else:
                        train_rows.append(r)
            else:
                train_rows.extend(rows[:-1])
                test_rows.append(rows[-1])

        train_df = pd.DataFrame(train_rows, columns=['user_id', 'book_id', 'rating'])
        test_df = pd.DataFrame(test_rows, columns=['user_id', 'book_id', 'rating'])
        return train_df, test_df

    @staticmethod
    def _ndcg_at_k(recommended_ids: list[int], relevant_ids: set[int], k: int) -> float:
        if not relevant_ids or not recommended_ids:
            return 0.0
        dcg = 0.0
        for rank, bid in enumerate(recommended_ids[:k], start=1):
            if bid in relevant_ids:
                dcg += 1.0 / math.log2(rank + 1)
        ideal_hits = min(len(relevant_ids), k)
        idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
        return dcg / idcg if idcg > 0 else 0.0

    @staticmethod
    def _intra_list_diversity(recommended_ids: list[int], cb_engine: ContentBasedRecommender) -> float:
        if len(recommended_ids) < 2 or cb_engine.tfidf_matrix is None:
            return 0.0
        indices = [cb_engine.id_to_idx[bid] for bid in recommended_ids if bid in cb_engine.id_to_idx]
        if len(indices) < 2:
            return 0.0
        sub_matrix = cb_engine.tfidf_matrix[indices]
        sim_matrix = cosine_similarity(sub_matrix)
        n = len(indices)
        pairwise_sum = 0.0
        pairs = 0
        for i in range(n):
            for j in range(i + 1, n):
                pairwise_sum += float(sim_matrix[i, j])
                pairs += 1
        avg_sim = pairwise_sum / pairs if pairs > 0 else 0.0
        return max(0.0, min(1.0, 1.0 - avg_sim))

    def evaluate(
        self,
        books: list[Book] | None = None,
        ratings_df: pd.DataFrame | None = None,
    ) -> EvaluationReport:
        if books is None:
            books = list(
                Book.objects.filter(is_available=True, is_personal=False)
                .prefetch_related('authors', 'categories')
                .order_by('book_id')
            )
        if ratings_df is None:
            qs = Rating.objects.filter(is_approved=True).values('user_id', 'book_id', 'rating')
            ratings_df = pd.DataFrame.from_records(qs)

        if not books or ratings_df.empty:
            return EvaluationReport(
                k=self.k,
                evaluated_users=0,
                precision_at_k=0.0,
                recall_at_k=0.0,
                f1_at_k=0.0,
                ndcg_at_k=0.0,
                coverage=0.0,
                diversity=0.0,
            )

        train_df, test_df = self.train_test_split(ratings_df)
        if test_df.empty:
            return EvaluationReport(
                k=self.k,
                evaluated_users=0,
                precision_at_k=0.0,
                recall_at_k=0.0,
                f1_at_k=0.0,
                ndcg_at_k=0.0,
                coverage=0.0,
                diversity=0.0,
            )

        # Train hybrid engine STRICTLY on train_df (zero test data leakage)
        recommender = HybridRecommender(books=books, ratings_df=train_df)
        test_user_ids = sorted(test_df['user_id'].unique().tolist())
        users_by_id = {u.user_id: u for u in User.objects.filter(user_id__in=test_user_ids)}

        precisions, recalls, f1s, ndcgs, diversities = [], [], [], [], []
        all_recommended_ids: set[int] = set()

        for uid in test_user_ids:
            user = users_by_id.get(uid)
            if user is None:
                continue
            relevant_ids = set(
                test_df[(test_df['user_id'] == uid) & (test_df['rating'] >= self.relevance_threshold)]['book_id'].tolist()
            )
            if not relevant_ids:
                continue

            recs = recommender.recommend_for_user(
                user=user,
                top_n=self.k,
                exclude_rated=True,
                exclude_completed=False,  # do not leak test completions via ReadingHistory
                persist_logs=False,
                explicit_completed_ids=set(),
            )
            rec_ids = [r.book.book_id for r in recs]
            all_recommended_ids.update(rec_ids)

            hits = len(set(rec_ids) & relevant_ids)
            prec = hits / self.k if self.k > 0 else 0.0
            rec = hits / len(relevant_ids) if relevant_ids else 0.0
            f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
            ndcg = self._ndcg_at_k(rec_ids, relevant_ids, self.k)
            div = self._intra_list_diversity(rec_ids, recommender.cb_engine)

            precisions.append(prec)
            recalls.append(rec)
            f1s.append(f1)
            ndcgs.append(ndcg)
            diversities.append(div)

        n_eval = len(precisions)
        coverage = len(all_recommended_ids) / len(books) if books else 0.0

        return EvaluationReport(
            k=self.k,
            evaluated_users=n_eval,
            precision_at_k=round(float(np.mean(precisions)) if n_eval else 0.0, 4),
            recall_at_k=round(float(np.mean(recalls)) if n_eval else 0.0, 4),
            f1_at_k=round(float(np.mean(f1s)) if n_eval else 0.0, 4),
            ndcg_at_k=round(float(np.mean(ndcgs)) if n_eval else 0.0, 4),
            coverage=round(float(coverage), 4),
            diversity=round(float(np.mean(diversities)) if n_eval else 0.0, 4),
        )
