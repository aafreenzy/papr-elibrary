from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from library.models import Book
from reviews.models import Rating

User = get_user_model()


class RatingsAndReviewsTests(TestCase):
    """Covers Stage 14 (Ratings & Reviews CRUD, constraints, averages, moderation)."""

    def setUp(self):
        self.client = Client()
        self.u1 = User.objects.create_user(username='rev1', email='rev1@example.com', password='ValidPassword123!')
        self.u2 = User.objects.create_user(username='rev2', email='rev2@example.com', password='ValidPassword123!')
        self.admin = User.objects.create_user(
            username='revadmin',
            email='revadmin@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.book = Book.objects.create(title='Designing Data-Intensive Applications', isbn='9781449373320')

    def test_submit_update_delete_and_average_rating(self):
        self.client.login(username='rev1', password='ValidPassword123!')

        # Reject invalid rating (6)
        self.client.post(reverse('reviews:submit_rating', args=[self.book.book_id]), {
            'rating': 6,
            'review_text': 'Invalid',
        })
        self.assertEqual(Rating.objects.count(), 0)

        # Submit valid rating (5)
        self.client.post(reverse('reviews:submit_rating', args=[self.book.book_id]), {
            'rating': 5,
            'review_text': 'Outstanding!',
        })
        self.assertEqual(Rating.objects.filter(user=self.u1, book=self.book).count(), 1)

        # Submitting again updates existing rating rather than duplicating
        self.client.post(reverse('reviews:submit_rating', args=[self.book.book_id]), {
            'rating': 4,
            'review_text': 'Updated review.',
        })
        self.assertEqual(Rating.objects.filter(user=self.u1, book=self.book).count(), 1)
        r1 = Rating.objects.get(user=self.u1, book=self.book)
        self.assertEqual(r1.rating, 4)

        # Second user rates 2 -> average should be (4 + 2) / 2 = 3.0
        self.client.login(username='rev2', password='ValidPassword123!')
        self.client.post(reverse('reviews:submit_rating', args=[self.book.book_id]), {
            'rating': 2,
            'review_text': 'Too dense.',
        })
        detail_resp = self.client.get(reverse('library:book_detail', args=[self.book.book_id]))
        self.assertEqual(detail_resp.context['avg_rating'], 3.0)
        self.assertEqual(detail_resp.context['total_ratings'], 2)

        # User2 cannot delete User1's review
        resp_del_other = self.client.post(reverse('reviews:delete_rating', args=[r1.rating_id]))
        self.assertEqual(resp_del_other.status_code, 404)
        self.assertTrue(Rating.objects.filter(rating_id=r1.rating_id).exists())

        # User1 deletes own review
        self.client.login(username='rev1', password='ValidPassword123!')
        resp_del_own = self.client.post(reverse('reviews:delete_rating', args=[r1.rating_id]))
        self.assertEqual(resp_del_own.status_code, 302)
        self.assertFalse(Rating.objects.filter(rating_id=r1.rating_id).exists())
