"""
Hybrid Book Recommendation Engine (Stages 16, 17, 18).

Combines:
1. Content-Based Filtering (TF-IDF + Cosine Similarity over title, authors, categories, description).
2. User-Based Collaborative Filtering (mean-centered cosine similarity on user-item rating matrix).
3. Hybrid Weighted Blending: Hybrid = W_cb * S_cb + W_cf * S_cf (default 0.60 / 0.40) with
   graceful cold-start fallback using UserInterests and Bayesian popularity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

import numpy as np
import pandas as pd
from django.conf import settings
from django.db import transaction
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from accounts.models import UserInterest
from library.models import Book
from reading.models import ReadingHistory
from reviews.models import Rating
from .models import RecommendationLog


def _clean_text(value: str) -> str:
    text = re.sub(r'[^a-zA-Z0-9\s]+', ' ', (value or '').lower())
    return re.sub(r'\s+', ' ', text).strip()


def _min_max_normalize(scores: np.ndarray) -> np.ndarray:
    """Normalize a 1D score array into [0.0, 1.0]."""
    if scores.size == 0:
        return scores
    min_val = float(np.min(scores))
    max_val = float(np.max(scores))
    if max_val - min_val > 1e-9:
        return (scores - min_val) / (max_val - min_val)
    return np.clip(scores, 0.0, 1.0)


@dataclass
class RecommendationItem:
    book: Book
    content_score: float
    collaborative_score: float
    hybrid_score: float
    reason: str
    predicted_rating: float | None = None


class ContentBasedRecommender:
    """TF-IDF + cosine similarity content-based recommender over book metadata."""

    def __init__(self, books: list[Book]):
        self.books = books
        self.book_ids = [b.book_id for b in books]
        self.id_to_idx = {bid: idx for idx, bid in enumerate(self.book_ids)}
        self.vectorizer = TfidfVectorizer(
            stop_words='english',
            ngram_range=(1, 2),
            max_features=5000,
        )
        self.tfidf_matrix = self._fit_matrix()

    def _book_corpus_text(self, book: Book) -> str:
        authors = ' '.join(a.author_name for a in book.authors.all())
        categories = ' '.join(c.category_name for c in book.categories.all())
        # Repeat title & categories to emphasize core topical terms over long descriptions
        raw = f'{book.title} {book.title} {authors} {categories} {categories} {book.language} {book.description}'
        return _clean_text(raw)

    def _fit_matrix(self):
        if not self.books:
            return None
        corpus = [self._book_corpus_text(b) for b in self.books]
        if not any(corpus):
            return None
        try:
            return self.vectorizer.fit_transform(corpus)
        except ValueError:
            return None

    def similar_books(self, target_book_id: int, top_n: int = 5) -> list[tuple[Book, float]]:
        """Return top-N books most similar in metadata to target_book_id."""
        if self.tfidf_matrix is None or target_book_id not in self.id_to_idx:
            return []
        idx = self.id_to_idx[target_book_id]
        sims = cosine_similarity(self.tfidf_matrix[idx], self.tfidf_matrix).flatten()
        ranked_indices = np.argsort(-sims)
        results = []
        for i in ranked_indices:
            if i == idx:
                continue
            results.append((self.books[i], round(float(sims[i]), 4)))
            if len(results) >= top_n:
                break
        return results

    def score_for_user(
        self,
        liked_book_weights: dict[int, float],
        interest_terms: list[str],
    ) -> tuple[dict[int, float], dict[int, str]]:
        """
        Build a weighted TF-IDF user profile vector and score all books.
        Returns ({book_id: normalized_score}, {book_id: top_matched_seed_title_or_interest}).
        """
        if self.tfidf_matrix is None or not self.books:
            return {}, {}

        n_features = self.tfidf_matrix.shape[1]
        profile_vec = np.zeros((1, n_features), dtype=float)
        seed_books: list[tuple[Book, float]] = []

        for bid, weight in liked_book_weights.items():
            if bid in self.id_to_idx and weight > 0:
                idx = self.id_to_idx[bid]
                profile_vec += weight * self.tfidf_matrix[idx].toarray()
                seed_books.append((self.books[idx], weight))

        cleaned_interests = _clean_text(' '.join(interest_terms))
        if cleaned_interests:
            interest_vec = self.vectorizer.transform([cleaned_interests]).toarray()
            profile_vec += 1.25 * interest_vec

        if np.linalg.norm(profile_vec) <= 1e-9:
            return {bid: 0.0 for bid in self.book_ids}, {}

        raw_sims = cosine_similarity(profile_vec, self.tfidf_matrix).flatten()
        norm_sims = _min_max_normalize(raw_sims)

        top_seed_title = ''
        if seed_books:
            seed_books.sort(key=lambda x: -x[1])
            top_seed_title = seed_books[0][0].title

        scores = {}
        reasons = {}
        for idx, bid in enumerate(self.book_ids):
            scores[bid] = float(norm_sims[idx])
            if top_seed_title and raw_sims[idx] > 0.05:
                reasons[bid] = f'Similar to "{top_seed_title}"'
            elif interest_terms and raw_sims[idx] > 0.02:
                reasons[bid] = f'Matches your interest in {interest_terms[0]}'
            else:
                reasons[bid] = ''
        return scores, reasons


class CollaborativeFilteringRecommender:
    """User-based collaborative filtering with mean-centered cosine similarity."""

    def __init__(self, ratings_df: pd.DataFrame, min_user_ratings: int = 2):
        self.ratings_df = ratings_df
        self.min_user_ratings = min_user_ratings
        self.matrix = self._build_matrix()

    def _build_matrix(self) -> pd.DataFrame:
        if self.ratings_df is None or self.ratings_df.empty:
            return pd.DataFrame()
        pivoted = self.ratings_df.pivot_table(
            index='user_id',
            columns='book_id',
            values='rating',
            aggfunc='mean',
        )
        return pivoted

    def predict_for_user(
        self,
        user_id: int,
        candidate_book_ids: Iterable[int],
    ) -> tuple[dict[int, float], bool]:
        """
        Predict normalized [0, 1] collaborative scores for candidate_book_ids.
        Returns (score_map, cf_is_active).
        """
        candidate_list = list(candidate_book_ids)
        empty_scores = {bid: 0.0 for bid in candidate_list}

        if self.matrix.empty or user_id not in self.matrix.index:
            return empty_scores, False

        user_row = self.matrix.loc[user_id]
        user_rated = user_row.dropna()
        if len(user_rated) < self.min_user_ratings or len(self.matrix.index) < 2:
            return empty_scores, False

        # Mean-center ratings per user; if a user has zero variance or no positive peers,
        # fall back to neutral-midpoint centering (rating - 3.0) so sparse high-star peers still match.
        user_means = self.matrix.mean(axis=1)
        centered = self.matrix.sub(user_means, axis=0).fillna(0.0)
        target_vec = centered.loc[user_id].values.reshape(1, -1)

        positive_peers = pd.Series(dtype=float)
        if np.linalg.norm(target_vec) > 1e-9:
            sims = cosine_similarity(target_vec, centered.values).flatten()
            peer_sims = pd.Series(sims, index=centered.index).drop(index=user_id, errors='ignore')
            positive_peers = peer_sims[peer_sims > 0.0]

        use_midpoint = False
        if positive_peers.empty:
            use_midpoint = True
            centered = self.matrix.sub(3.0).fillna(0.0)
            target_vec = centered.loc[user_id].values.reshape(1, -1)
            if np.linalg.norm(target_vec) <= 1e-9:
                return empty_scores, False
            sims = cosine_similarity(target_vec, centered.values).flatten()
            peer_sims = pd.Series(sims, index=centered.index).drop(index=user_id, errors='ignore')
            positive_peers = peer_sims[peer_sims > 0.0]
            if positive_peers.empty:
                return empty_scores, False

        target_mean = 3.0 if use_midpoint else float(user_means.loc[user_id])
        predicted_scores: dict[int, float] = {}
        any_peer_prediction = False

        for bid in candidate_list:
            if bid not in self.matrix.columns:
                predicted_scores[bid] = 0.0
                continue
            col = self.matrix[bid]
            raters = col.dropna().index.intersection(positive_peers.index)
            if len(raters) == 0:
                predicted_scores[bid] = 0.0
                continue

            any_peer_prediction = True
            weights = positive_peers.loc[raters]
            peer_offsets = (col.loc[raters] - 3.0) if use_midpoint else (col.loc[raters] - user_means.loc[raters])
            denom = float(weights.abs().sum())
            pred_rating = target_mean + float((weights * peer_offsets).sum()) / denom if denom > 0 else target_mean
            # Scale rating [1, 5] -> [0.0, 1.0]
            predicted_scores[bid] = float(np.clip((pred_rating - 1.0) / 4.0, 0.0, 1.0))

        return predicted_scores, any_peer_prediction


class HybridRecommender:
    """
    Hybrid recommendation engine blending normalized Content-Based and Collaborative Filtering.
    Default formula: Hybrid = 0.60 * Content + 0.40 * Collaborative (configurable via settings).
    """

    def __init__(
        self,
        books: list[Book] | None = None,
        ratings_df: pd.DataFrame | None = None,
        content_weight: float | None = None,
        collaborative_weight: float | None = None,
        min_user_ratings_for_cf: int | None = None,
    ):
        self.content_weight = (
            content_weight if content_weight is not None else getattr(settings, 'REC_WEIGHT_CONTENT', 0.60)
        )
        self.collaborative_weight = (
            collaborative_weight if collaborative_weight is not None else getattr(settings, 'REC_WEIGHT_COLLABORATIVE', 0.40)
        )
        self.min_cf_ratings = (
            min_user_ratings_for_cf
            if min_user_ratings_for_cf is not None
            else getattr(settings, 'REC_MIN_USER_RATINGS_FOR_CF', 2)
        )

        if books is None:
            books = list(
                Book.objects.filter(is_available=True, is_personal=False)
                .prefetch_related('authors', 'categories')
                .order_by('book_id')
            )
        self.books = books

        if ratings_df is None:
            qs = Rating.objects.filter(is_approved=True).values('user_id', 'book_id', 'rating')
            ratings_df = pd.DataFrame.from_records(qs)
        if ratings_df.empty:
            ratings_df = pd.DataFrame(columns=['user_id', 'book_id', 'rating'])
        self.ratings_df = ratings_df

        self.cb_engine = ContentBasedRecommender(self.books)
        self.cf_engine = CollaborativeFilteringRecommender(self.ratings_df, min_user_ratings=self.min_cf_ratings)
        self.popularity_scores = self._compute_bayesian_popularity()

    def _compute_bayesian_popularity(self) -> dict[int, float]:
        """Bayesian average popularity normalized to [0, 1] for cold-start tie-breaking."""
        if self.ratings_df.empty:
            return {b.book_id: 0.0 for b in self.books}
        global_mean = float(self.ratings_df['rating'].mean())
        m = 2.0  # smoothing prior
        grouped = self.ratings_df.groupby('book_id')['rating'].agg(['count', 'mean'])
        pop = {}
        for b in self.books:
            if b.book_id in grouped.index:
                v = float(grouped.loc[b.book_id, 'count'])
                r = float(grouped.loc[b.book_id, 'mean'])
                bayes = (v / (v + m)) * r + (m / (v + m)) * global_mean
                pop[b.book_id] = float(np.clip((bayes - 1.0) / 4.0, 0.0, 1.0))
            else:
                pop[b.book_id] = float(np.clip((global_mean - 1.0) / 4.0, 0.0, 1.0)) * 0.5
        return pop

    def recommend_for_user(
        self,
        user,
        top_n: int = 10,
        exclude_rated: bool = True,
        exclude_completed: bool = True,
        persist_logs: bool = False,
        explicit_interest_terms: list[str] | None = None,
        explicit_completed_ids: set[int] | None = None,
    ) -> list[RecommendationItem]:
        """Generate top-N explainable hybrid recommendations for a user."""
        if not self.books:
            return []

        user_id = user.user_id

        # Extract user's ratings from the engine's ratings_df (never leaking held-out test ratings!)
        user_ratings = self.ratings_df[self.ratings_df['user_id'] == user_id]
        rated_map = {int(row['book_id']): float(row['rating']) for _, row in user_ratings.iterrows()}

        if explicit_completed_ids is not None:
            completed_ids = set(explicit_completed_ids)
            in_progress_ids: set[int] = set()
        elif exclude_completed:
            hist_rows = ReadingHistory.objects.filter(user_id=user_id).values('book_id', 'status')
            completed_ids = {r['book_id'] for r in hist_rows if r['status'] == ReadingHistory.Status.COMPLETED}
            in_progress_ids = {r['book_id'] for r in hist_rows if r['status'] == ReadingHistory.Status.CURRENTLY_READING}
        else:
            completed_ids = set()
            in_progress_ids = set()

        excluded_ids = set()
        if exclude_rated:
            excluded_ids.update(rated_map.keys())
        if exclude_completed:
            excluded_ids.update(completed_ids)

        candidates = [b for b in self.books if b.book_id not in excluded_ids]
        if not candidates:
            return []

        if explicit_interest_terms is not None:
            interest_terms = list(explicit_interest_terms)
        else:
            interest_terms = list(
                UserInterest.objects.filter(user_id=user_id)
                .select_related('category')
                .order_by('-preference_weight')
                .values_list('category__category_name', flat=True)
            )

        # Build positive profile weights from high ratings + active reading
        liked_weights: dict[int, float] = {}
        for bid, score in rated_map.items():
            if score >= 3.0:
                liked_weights[bid] = (score - 2.0) / 3.0  # 3->0.33, 4->0.67, 5->1.0
        for bid in in_progress_ids:
            liked_weights.setdefault(bid, 0.5)

        has_content_signal = bool(liked_weights or interest_terms)
        cb_scores, cb_reasons = self.cb_engine.score_for_user(liked_weights, interest_terms)

        candidate_ids = [b.book_id for b in candidates]
        cf_scores, cf_active = self.cf_engine.predict_for_user(user_id, candidate_ids)

        items: list[RecommendationItem] = []
        for book in candidates:
            bid = book.book_id
            s_cb = cb_scores.get(bid, 0.0)
            s_cf = cf_scores.get(bid, 0.0)
            s_pop = self.popularity_scores.get(bid, 0.0)

            if cf_active and s_cf > 0.0:
                total_w = self.content_weight + self.collaborative_weight
                w_cb = self.content_weight / total_w
                w_cf = self.collaborative_weight / total_w
                hybrid = (w_cb * s_cb) + (w_cf * s_cf)
                cb_note = cb_reasons.get(bid) or 'Matches your reading profile'
                reason = f'{cb_note} · also loved by readers with similar taste'
            elif has_content_signal:
                # Cold-start CF fallback: rely on Content-Based + Bayesian popularity tie-breaker
                hybrid = (0.85 * s_cb) + (0.15 * s_pop)
                cb_note = cb_reasons.get(bid) or 'Aligns with your selected interests'
                reason = f'{cb_note}'
            else:
                # Pure cold-start (no ratings and no interests): deterministic popularity ranking
                hybrid = s_pop
                reason = 'Reader favourite across the library'

            items.append(
                RecommendationItem(
                    book=book,
                    content_score=round(s_cb, 4),
                    collaborative_score=round(s_cf, 4),
                    hybrid_score=round(hybrid, 4),
                    reason=reason,
                )
            )

        items.sort(key=lambda item: (-item.hybrid_score, -item.content_score, item.book.title))
        top_items = items[:top_n]

        ml_preds = MLRatingPredictor(self.books, self.cb_engine, self.popularity_scores).predict_for_user(
            user,
            target_book_ids=[item.book.book_id for item in top_items],
        )
        for item in top_items:
            item.predicted_rating = ml_preds.get(item.book.book_id)

        if persist_logs and top_items:
            with transaction.atomic():
                RecommendationLog.objects.bulk_create([
                    RecommendationLog(
                        user=user,
                        book=item.book,
                        content_score=Decimal(f'{item.content_score:.4f}'),
                        collaborative_score=Decimal(f'{item.collaborative_score:.4f}'),
                        recommendation_score=Decimal(f'{item.hybrid_score:.4f}'),
                        recommendation_reason=item.reason,
                    )
                    for item in top_items
                ])

        return top_items


def recommend_from_seeds(seed_book_ids: list[int], top_n: int = 12) -> list[RecommendationItem]:
    """Generate instant content-based recommendations from a list of seed book IDs (works for guests too)."""
    clean_ids = [int(bid) for bid in seed_book_ids if str(bid).isdigit()]
    if not clean_ids:
        return []

    from django.db.models import Avg, Count, Q
    books = list(
        Book.objects.filter(is_personal=False)
        .annotate(
            avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
            rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
        )
        .prefetch_related('authors', 'categories')
        .order_by('-avg_rating', '-rating_count', 'title')
    )
    if not books:
        return []

    cb = ContentBasedRecommender(books)
    weights = {bid: 1.0 for bid in clean_ids}
    seed_books = [b for b in books if b.book_id in weights]
    seed_titles = ', '.join(b.title for b in seed_books[:3])
    seed_cats = {c.category_name for b in seed_books for c in b.categories.all()}

    cb_scores, _ = cb.score_for_user(weights, [])
    items: list[RecommendationItem] = []
    for book in books:
        if book.book_id in weights:
            continue
        score = cb_scores.get(book.book_id, 0.0)
        book_cats = [c.category_name for c in book.categories.all()]
        shared = [c for c in book_cats if c in seed_cats]
        if shared:
            reason = f"Shares {', '.join(shared[:2])} with {seed_titles}"
        elif seed_titles:
            reason = f"Similar themes & style to {seed_titles}"
        else:
            reason = 'Matches your selected reads'
        items.append(
            RecommendationItem(
                book=book,
                content_score=round(score, 4),
                collaborative_score=0.0,
                hybrid_score=round(score, 4),
                reason=reason,
            )
        )

    items.sort(key=lambda item: (-item.hybrid_score, -float(item.book.avg_rating or 0), item.book.title))
    return items[:top_n]


def build_reader_dna(user) -> dict:
    """Compute a user's Reader DNA genre breakdown from interests, reading history, and ratings."""
    if not getattr(user, 'is_authenticated', False):
        return {'labels': [], 'scores': [], 'counts': [], 'top_genre': '', 'total_signals': 0}

    from collections import defaultdict
    from reading.models import ReadingHistory
    from reviews.models import Rating

    weights: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    total_signals = 0

    for interest in user.interests.select_related('category'):
        name = interest.category.category_name
        weights[name] += 2.0
        counts[name] += 1
        total_signals += 1

    for hist in ReadingHistory.objects.filter(user=user).select_related('book').prefetch_related('book__categories'):
        w = 2.5 if hist.status == ReadingHistory.Status.COMPLETED else 1.5
        for cat in hist.book.categories.all():
            weights[cat.category_name] += w
            counts[cat.category_name] += 1
        total_signals += 1

    for rating in Rating.objects.filter(user=user).select_related('book').prefetch_related('book__categories'):
        w = max(0.5, float(rating.rating) / 2.0)
        for cat in rating.book.categories.all():
            weights[cat.category_name] += w
            counts[cat.category_name] += 1
        total_signals += 1

    if not weights:
        return {'labels': [], 'scores': [], 'counts': [], 'top_genre': '', 'total_signals': 0}

    ranked = sorted(weights.items(), key=lambda x: (-x[1], x[0]))[:6]
    total_weight = sum(w for _, w in ranked) or 1.0
    labels = [name for name, _ in ranked]
    scores = [round((w / total_weight) * 100, 1) for _, w in ranked]
    genre_counts = [counts[name] for name, _ in ranked]

    return {
        'labels': labels,
        'scores': scores,
        'counts': genre_counts,
        'top_genre': labels[0],
        'total_signals': total_signals,
    }


class MLRatingPredictor:
    """Supervised Ridge Regression predictor over TF-IDF book features for personalized star-rating prediction."""

    def __init__(
        self,
        books: list[Book],
        cb_recommender: ContentBasedRecommender | None = None,
        popularity_scores: dict[int, float] | None = None,
    ):
        self.books = books
        self.cb = cb_recommender or ContentBasedRecommender(books)
        self.popularity_scores = popularity_scores or {}

    def predict_for_user(self, user, target_book_ids: list[int] | None = None) -> dict[int, float]:
        """Predict expected rating (1.0–5.0) for target_book_ids (or all books if None)."""
        if not getattr(user, 'is_authenticated', False) or self.cb.tfidf_matrix is None or not self.books:
            return {}

        from sklearn.linear_model import Ridge
        from reading.models import ReadingHistory
        from reviews.models import Rating

        target_ids = set(target_book_ids) if target_book_ids is not None else set(self.cb.book_ids)
        train_map: dict[int, float] = {}

        for r in Rating.objects.filter(user=user).only('book_id', 'rating'):
            if r.book_id in self.cb.id_to_idx:
                train_map[r.book_id] = float(r.rating)

        for hist in ReadingHistory.objects.filter(user=user).only('book_id', 'status'):
            if hist.book_id in self.cb.id_to_idx and hist.book_id not in train_map:
                if hist.status == ReadingHistory.Status.COMPLETED:
                    train_map[hist.book_id] = 4.2
                elif hist.status == ReadingHistory.Status.CURRENTLY_READING:
                    train_map[hist.book_id] = 3.8

        predictions: dict[int, float] = {}
        target_indices = [self.cb.id_to_idx[bid] for bid in target_ids if bid in self.cb.id_to_idx]
        if not target_indices:
            return predictions

        if len(train_map) >= 2:
            train_indices = [self.cb.id_to_idx[bid] for bid in train_map]
            y_train = np.array([train_map[bid] for bid in train_map], dtype=float)
            X_train = self.cb.tfidf_matrix[train_indices]
            X_target = self.cb.tfidf_matrix[target_indices]

            model = Ridge(alpha=1.5)
            model.fit(X_train, y_train)
            raw_preds = model.predict(X_target)

            for idx, raw_val in zip(target_indices, raw_preds):
                bid = self.cb.book_ids[idx]
                pop = self.popularity_scores.get(bid, 0.3)
                blended = 0.85 * float(raw_val) + 0.15 * (3.2 + 1.5 * pop)
                predictions[bid] = round(max(1.0, min(5.0, blended)), 1)
            return predictions

        # Cold-start fallback: genre interests + similarity to single signal + popularity
        interest_terms = list(user.interests.select_related('category').values_list('category__category_name', flat=True))
        cb_scores, _ = self.cb.score_for_user(train_map, interest_terms)
        for idx in target_indices:
            bid = self.cb.book_ids[idx]
            s_cb = cb_scores.get(bid, 0.0)
            s_pop = self.popularity_scores.get(bid, 0.3)
            est = 3.1 + (1.2 * s_cb) + (0.6 * s_pop)
            predictions[bid] = round(max(1.0, min(5.0, est)), 1)
        return predictions
