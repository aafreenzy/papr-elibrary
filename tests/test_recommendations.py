import pandas as pd
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import UserInterest
from library.models import Author, Book, BookAuthor, BookCategory, Category
from reading.models import ReadingHistory
from recommendations.engine import (
    CollaborativeFilteringRecommender,
    ContentBasedRecommender,
    HybridRecommender,
)
from recommendations.evaluation import RecommenderEvaluator
from recommendations.models import RecommendationLog
from reviews.models import Rating

User = get_user_model()


class RecommendationEngineTests(TestCase):
    """Covers Stages 16 (Content-Based), 17 (Collaborative), 18 (Hybrid), 19 (Evaluation)."""

    def setUp(self):
        self.cat_db = Category.objects.create(category_name='Databases')
        self.cat_fic = Category.objects.create(category_name='Romantic Fiction')
        self.a_db = Author.objects.create(author_name='Abraham Silberschatz')
        self.a_fic = Author.objects.create(author_name='Jane Austen')

        self.b_db1 = Book.objects.create(
            title='Database System Concepts',
            description='Relational database normalization SQL indexing transactions B-tree',
        )
        BookAuthor.objects.create(book=self.b_db1, author=self.a_db)
        BookCategory.objects.create(book=self.b_db1, category=self.cat_db)

        self.b_db2 = Book.objects.create(
            title='SQL Indexing and Normalization Guide',
            description='Relational SQL database queries indexing transactions performance',
        )
        BookAuthor.objects.create(book=self.b_db2, author=self.a_db)
        BookCategory.objects.create(book=self.b_db2, category=self.cat_db)

        self.b_db3 = Book.objects.create(
            title='Distributed Database Systems',
            description='Transaction ACID properties distributed replication SQL storage',
        )
        BookCategory.objects.create(book=self.b_db3, category=self.cat_db)

        self.b_fic = Book.objects.create(
            title='Pride and Regency Manners',
            description='Countryside ballrooms marriage courtship Victorian society',
        )
        BookAuthor.objects.create(book=self.b_fic, author=self.a_fic)
        BookCategory.objects.create(book=self.b_fic, category=self.cat_fic)

        self.u1 = User.objects.create_user(username='rec_u1', email='rec_u1@example.com', password='ValidPassword123!')
        self.u2 = User.objects.create_user(username='rec_u2', email='rec_u2@example.com', password='ValidPassword123!')
        self.u_cold = User.objects.create_user(username='rec_cold', email='rec_cold@example.com', password='ValidPassword123!')

        # Peer u2 and target u1 both love b_db1 and b_db2; u2 also loves b_db3 and dislikes b_fic
        Rating.objects.create(user=self.u1, book=self.b_db1, rating=5)
        Rating.objects.create(user=self.u1, book=self.b_db2, rating=4)
        Rating.objects.create(user=self.u2, book=self.b_db1, rating=5)
        Rating.objects.create(user=self.u2, book=self.b_db2, rating=5)
        Rating.objects.create(user=self.u2, book=self.b_db3, rating=5)
        Rating.objects.create(user=self.u2, book=self.b_fic, rating=1)

    def test_content_based_ranks_similar_book_higher(self):
        books = list(Book.objects.prefetch_related('authors', 'categories'))
        cb = ContentBasedRecommender(books)
        similar = cb.similar_books(self.b_db1.book_id, top_n=3)
        sim_ids = [b.book_id for b, _ in similar]
        self.assertIn(self.b_db2.book_id, sim_ids[:2])
        self.assertGreater(similar[0][1], similar[-1][1])

    def test_collaborative_filtering_uses_similar_user_preferences(self):
        df = pd.DataFrame.from_records(Rating.objects.values('user_id', 'book_id', 'rating'))
        cf = CollaborativeFilteringRecommender(df, min_user_ratings=2)
        scores, active = cf.predict_for_user(self.u1.user_id, [self.b_db3.book_id, self.b_fic.book_id])
        self.assertTrue(active)
        self.assertGreater(scores[self.b_db3.book_id], scores[self.b_fic.book_id])

    def test_hybrid_recommendation_excludes_completed_and_logs(self):
        ReadingHistory.objects.create(
            user=self.u1,
            book=self.b_db3,
            status=ReadingHistory.Status.COMPLETED,
            progress_percentage=100,
        )
        engine = HybridRecommender()
        recs = engine.recommend_for_user(self.u1, top_n=5, persist_logs=True)
        rec_ids = [r.book.book_id for r in recs]
        # Rated books (b_db1, b_db2) and completed book (b_db3) are excluded
        self.assertNotIn(self.b_db1.book_id, rec_ids)
        self.assertNotIn(self.b_db2.book_id, rec_ids)
        self.assertNotIn(self.b_db3.book_id, rec_ids)
        self.assertGreaterEqual(RecommendationLog.objects.filter(user=self.u1).count(), 1)

    def test_cold_start_user_receives_interest_and_popularity_fallback(self):
        # User with no ratings and no interests
        engine = HybridRecommender()
        recs_no_pref = engine.recommend_for_user(self.u_cold, top_n=4)
        self.assertTrue(len(recs_no_pref) > 0)
        self.assertIn('Reader favourite', recs_no_pref[0].reason)

        # Add Romantic Fiction interest -> romantic book rises to top
        UserInterest.objects.create(user=self.u_cold, category=self.cat_fic, preference_weight=5.00)
        recs_with_pref = engine.recommend_for_user(self.u_cold, top_n=4)
        self.assertEqual(recs_with_pref[0].book.book_id, self.b_fic.book_id)
        self.assertIn('Romantic Fiction', recs_with_pref[0].reason)

    def test_hybrid_view_and_offline_evaluator_handle_sparse_and_empty_data(self):
        # Empty ratings DataFrame must not crash evaluator
        empty_report = RecommenderEvaluator(k=5).evaluate(
            books=list(Book.objects.all()),
            ratings_df=pd.DataFrame(columns=['user_id', 'book_id', 'rating']),
        )
        self.assertEqual(empty_report.evaluated_users, 0)
        self.assertEqual(empty_report.precision_at_k, 0.0)

        # Add enough ratings for evaluation split
        Rating.objects.create(user=self.u1, book=self.b_db3, rating=5)
        report = RecommenderEvaluator(k=3, min_ratings_per_user=3).evaluate()
        self.assertGreaterEqual(report.evaluated_users, 1)
        self.assertGreaterEqual(report.coverage, 0.0)
        self.assertLessEqual(report.coverage, 1.0)

        # Authenticated recommendations page loads cleanly
        client = Client()
        client.login(username='rec_u1', password='ValidPassword123!')
        resp = client.get(reverse('recommendations:for_you'))
        self.assertEqual(resp.status_code, 200)
