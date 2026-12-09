from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase

from accounts.models import UserInterest, UserProfile
from library.models import Author, Book, BookAuthor, BookCategory, Category
from reading.models import ReadingHistory, ReadingList, ReadingListItem
from reviews.models import Rating

User = get_user_model()


class DatabaseSchemaAndConstraintTests(TestCase):
    """Verifies relational tables, CHECK, and UNIQUE constraints."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='dbtester',
            email='dbtester@example.com',
            password='StrongPassword123!',
        )
        self.author = Author.objects.create(author_name='E. F. Codd', birth_year=1923)
        self.category = Category.objects.create(category_name='Databases', description='DBMS theory')
        self.book = Book.objects.create(
            title='Relational Model Fundamentals',
            isbn='9780000000001',
            publication_year=1970,
            language='English',
        )
        BookAuthor.objects.create(book=self.book, author=self.author)
        BookCategory.objects.create(book=self.book, category=self.category)

    def test_expected_tables_exist(self):
        expected = {
            'users', 'user_profiles', 'user_interests',
            'authors', 'categories', 'books', 'book_authors', 'book_categories',
            'api_import_logs', 'reading_lists', 'reading_list_items',
            'reading_history', 'ratings', 'recommendation_logs',
        }
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        self.assertTrue(expected.issubset(tables), f'Missing tables: {expected - tables}')

    def test_duplicate_rating_rejected_by_unique_constraint(self):
        Rating.objects.create(user=self.user, book=self.book, rating=5, review_text='Great!')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Rating.objects.create(user=self.user, book=self.book, rating=4, review_text='Duplicate')

    def test_rating_check_constraint_rejects_out_of_range(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO ratings (user_id, book_id, rating, review_text, is_approved, created_at, updated_at) "
                        "VALUES (%s, %s, 6, 'invalid rating', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                        [self.user.user_id, self.book.book_id],
                    )

    def test_reading_progress_check_constraint_rejects_out_of_range(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO reading_history (user_id, book_id, status, progress_percentage, last_accessed) "
                        "VALUES (%s, %s, 'currently_reading', 150, CURRENT_TIMESTAMP)",
                        [self.user.user_id, self.book.book_id],
                    )

    def test_reading_list_duplicate_book_rejected(self):
        rlist = ReadingList.objects.create(user=self.user, list_name='Favorites')
        ReadingListItem.objects.create(reading_list=rlist, book=self.book)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ReadingListItem.objects.create(reading_list=rlist, book=self.book)

    def test_multiple_books_without_isbn_allowed(self):
        b1 = Book.objects.create(title='No ISBN 1', isbn='')
        b2 = Book.objects.create(title='No ISBN 2', isbn=None)
        self.assertIsNone(b1.isbn)
        self.assertIsNone(b2.isbn)


class DatabaseTransactionAndFKTests(TransactionTestCase):
    """Tests true COMMIT-level FK enforcement and transaction rollbacks."""

    def test_foreign_key_enforcement_rejects_invalid_references(self):
        book = Book.objects.create(title='FK Target Book', isbn='9780000000002')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO ratings (user_id, book_id, rating, review_text, is_approved, created_at, updated_at) "
                        "VALUES (999999, %s, 5, 'bad fk', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                        [book.book_id],
                    )
        self.assertEqual(Rating.objects.count(), 0)

    def test_transaction_rollback_reverses_partial_writes(self):
        initial_count = Book.objects.count()
        try:
            with transaction.atomic():
                Book.objects.create(title='Rollback Book', isbn='9780000000099')
                raise RuntimeError('Simulated mid-transaction failure')
        except RuntimeError:
            pass
        self.assertEqual(Book.objects.count(), initial_count)
