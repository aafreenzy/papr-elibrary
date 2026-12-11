import io
import tempfile
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from accounts.models import UserInterest
from library.models import Author, Book, Category
from reading.models import ReadingHistory, ReadingList, ReadingListItem
from recommendations.models import RecommendationLog
from reviews.models import Rating

User = get_user_model()


def _pdf_bytes() -> bytes:
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


class EndToEndWorkflowTests(TestCase):
    """Covers Stage 24 complete reader and administrator journeys."""

    def setUp(self):
        self.cat_db = Category.objects.create(category_name='Databases', description='DBMS')
        self.cat_ai = Category.objects.create(category_name='Artificial Intelligence', description='AI')
        self.author = Author.objects.create(author_name='Abraham Silberschatz')
        self.seed_book = Book.objects.create(
            title='Database System Concepts',
            isbn='9780078022159',
            description='Relational database systems and SQL optimization.',
        )
        self.admin = User.objects.create_user(
            username='e2e_admin',
            email='e2e_admin@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )

    @patch('library.services.requests.Session.get')
    def test_complete_user_journey_persists_across_logout_and_login(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'numFound': 1,
            'docs': [{
                'key': '/works/OL99999W',
                'title': 'SQL Tuning Handbook',
                'author_name': ['Dan Tow'],
                'isbn': ['9780596005733'],
                'publisher': ["O'Reilly"],
                'first_publish_year': 2003,
                'language': ['eng'],
                'subject': ['Databases'],
            }],
        }
        mock_get.return_value = mock_resp

        client = Client()

        # 1. Register & auto-login
        resp = client.post(reverse('accounts:register'), {
            'username': 'e2e_student',
            'email': 'student@example.com',
            'full_name': 'E2E Student',
            'password1': 'StudentPass987!',
            'password2': 'StudentPass987!',
        })
        self.assertEqual(resp.status_code, 302)

        # 2. Select interests
        client.post(reverse('accounts:profile'), {
            'full_name': 'E2E Student',
            'preferred_language': 'English',
            'bio': 'Studying DBMS',
            'categories': [self.cat_db.category_id],
        })
        user = User.objects.get(username='e2e_student')
        self.assertEqual(UserInterest.objects.filter(user=user).count(), 1)

        # 3. Explore books & import via Open Library (admin action)
        self.assertEqual(client.get(reverse('library:explore')).status_code, 200)
        admin_client = Client()
        admin_client.force_login(self.admin)
        admin_client.post(reverse('library:api_import'), {
            'provider': Book.Source.OPEN_LIBRARY,
            'external_id': '/works/OL99999W',
            'title': 'SQL Tuning Handbook',
            'authors': 'Dan Tow',
            'isbn': '9780596005733',
            'publisher': "O'Reilly",
            'publication_year': '2003',
            'language': 'English',
            'categories': 'Databases',
            'description': 'Execution plans and SQL indexing.',
        })
        imported = Book.objects.get(isbn='9780596005733')

        # 4. View book detail, save to reading list, rate/review, update progress
        self.assertEqual(client.get(reverse('library:book_detail', args=[imported.book_id])).status_code, 200)
        default_list = ReadingList.objects.get(user=user, list_name='My Favorites')
        client.post(reverse('reading:add_to_list', args=[imported.book_id]), {'list_id': default_list.list_id})
        client.post(reverse('reviews:submit_rating', args=[imported.book_id]), {
            'rating': 5,
            'review_text': 'Very practical SQL indexing guide.',
        })
        client.post(reverse('reading:update_progress', args=[imported.book_id]), {
            'status': ReadingHistory.Status.CURRENTLY_READING,
            'progress_percentage': 60,
        })

        # 5. Generate recommendations
        rec_resp = client.get(reverse('recommendations:for_you'))
        self.assertEqual(rec_resp.status_code, 200)
        self.assertTrue(RecommendationLog.objects.filter(user=user).exists())

        # 6. Logout & log back in -> verify persistence
        client.post(reverse('accounts:logout'))
        client.post(reverse('accounts:login'), {'username': 'e2e_student', 'password': 'StudentPass987!'})
        self.assertTrue(ReadingListItem.objects.filter(reading_list=default_list, book=imported).exists())
        self.assertEqual(Rating.objects.get(user=user, book=imported).rating, 5)
        self.assertEqual(ReadingHistory.objects.get(user=user, book=imported).progress_percentage, 60)

    def test_complete_administrator_journey(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):
                client = Client()
                self.assertTrue(client.login(username='e2e_admin', password='AdminPassword123!'))

                # Add book with author, category, and permitted PDF
                pdf = SimpleUploadedFile('guide.pdf', _pdf_bytes(), content_type='application/pdf')
                resp_add = client.post(reverse('library:book_create'), {
                    'title': 'Admin Created DBMS Manual',
                    'isbn': '9780001112223',
                    'language': 'English',
                    'authors': [self.author.author_id],
                    'categories': [self.cat_db.category_id],
                    'pdf_file': pdf,
                    'is_available': True,
                })
                self.assertEqual(resp_add.status_code, 302)
                created = Book.objects.get(isbn='9780001112223')

                # Edit book
                resp_edit = client.post(reverse('library:book_edit', args=[created.book_id]), {
                    'title': 'Admin Edited DBMS Manual',
                    'isbn': '9780001112223',
                    'language': 'English',
                    'authors': [self.author.author_id],
                    'categories': [self.cat_db.category_id, self.cat_ai.category_id],
                    'is_available': True,
                })
                self.assertEqual(resp_edit.status_code, 302)
                created.refresh_from_db()
                self.assertEqual(created.title, 'Admin Edited DBMS Manual')

                # Inspect admin dashboard
                dash_resp = client.get(reverse('dashboard:admin_dashboard'))
                self.assertEqual(dash_resp.status_code, 200)
                self.assertEqual(dash_resp.context['totals']['books'], Book.objects.count())

                # Remove book
                resp_del = client.post(reverse('library:book_delete', args=[created.book_id]))
                self.assertEqual(resp_del.status_code, 302)
                self.assertFalse(Book.objects.filter(book_id=created.book_id).exists())
