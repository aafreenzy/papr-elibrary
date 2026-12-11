from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse

from library.models import Author, Book, BookAuthor, BookCategory, Category
from reading.models import ReadingHistory, ReadingList, ReadingListItem
from reviews.models import Rating

User = get_user_model()


class DashboardTests(TestCase):
    """Covers Stage 20 (User Dashboard) and Stage 21 (Admin Analytics & Manage Users)."""

    def setUp(self):
        self.client = Client()
        self.reader = User.objects.create_user(
            username='dashreader',
            email='dashreader@example.com',
            password='ValidPassword123!',
            role=User.Role.READER,
        )
        self.admin = User.objects.create_user(
            username='dashadmin',
            email='dashadmin@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.cat = Category.objects.create(category_name='Databases')
        self.author = Author.objects.create(author_name='C. J. Date')
        self.book = Book.objects.create(title='An Introduction to Database Systems', isbn='9780321197849')
        BookAuthor.objects.create(book=self.book, author=self.author)
        BookCategory.objects.create(book=self.book, category=self.cat)

    def test_user_dashboard_updates_dynamically_with_activity(self):
        self.client.login(username='dashreader', password='ValidPassword123!')
        resp1 = self.client.get(reverse('dashboard:user_dashboard'))
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp1.context['stats']['completed_count'], 0)
        self.assertEqual(resp1.context['stats']['ratings_count'], 0)

        # Add reading history, rating, and saved book
        ReadingHistory.objects.create(
            user=self.reader,
            book=self.book,
            status=ReadingHistory.Status.COMPLETED,
            progress_percentage=100,
        )
        Rating.objects.create(user=self.reader, book=self.book, rating=5, review_text='Classic')
        rlist = ReadingList.objects.create(user=self.reader, list_name='Core DBMS')
        ReadingListItem.objects.create(reading_list=rlist, book=self.book)

        resp2 = self.client.get(reverse('dashboard:user_dashboard'))
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.context['stats']['completed_count'], 1)
        self.assertEqual(resp2.context['stats']['ratings_count'], 1)
        self.assertEqual(resp2.context['stats']['saved_books_count'], 1)
        self.assertEqual(resp2.context['stats']['avg_rating_given'], 5.0)

    def test_admin_dashboard_restricted_and_matches_sql_aggregates(self):
        # Reader blocked
        self.client.login(username='dashreader', password='ValidPassword123!')
        self.assertEqual(self.client.get(reverse('dashboard:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:manage_users')).status_code, 403)

        # Admin allowed & figures match direct SQL COUNT queries
        Rating.objects.create(user=self.reader, book=self.book, rating=4)
        self.client.login(username='dashadmin', password='AdminPassword123!')
        resp = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(resp.status_code, 200)
        totals = resp.context['totals']

        with connection.cursor() as cursor:
            cursor.execute('SELECT COUNT(*) FROM users')
            sql_users = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM books')
            sql_books = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM authors')
            sql_authors = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM categories')
            sql_categories = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM ratings')
            sql_ratings = cursor.fetchone()[0]

        self.assertEqual(totals['users'], sql_users)
        self.assertEqual(totals['books'], sql_books)
        self.assertEqual(totals['authors'], sql_authors)
        self.assertEqual(totals['categories'], sql_categories)
        self.assertEqual(totals['ratings'], sql_ratings)

        # Manage users toggle active
        self.client.post(reverse('dashboard:toggle_user_active', args=[self.reader.user_id]))
        self.reader.refresh_from_db()
        self.assertFalse(self.reader.is_active)
