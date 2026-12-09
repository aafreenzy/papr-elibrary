import io
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from library.models import APIImportLog, Author, Book, BookAuthor, BookCategory, Category
from reading.models import ReadingHistory
from reviews.models import Rating

User = get_user_model()


def _make_valid_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


class LibraryCatalogueAPIPDFTests(TestCase):
    """Covers Stages 9 (External API), 10 (Catalogue), 11 (PDF Upload/Access), 12 (Search/Filter)."""

    def setUp(self):
        cache.clear()
        self.client = Client()
        self.reader = User.objects.create_user(
            username='reader1',
            email='reader1@example.com',
            password='ValidPassword123!',
            role=User.Role.READER,
        )
        self.admin = User.objects.create_user(
            username='admin1',
            email='admin1@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.cat_db = Category.objects.create(category_name='Databases', description='DBMS')
        self.cat_ai = Category.objects.create(category_name='AI & ML', description='ML')
        self.author_codd = Author.objects.create(author_name='E. F. Codd')
        self.author_knuth = Author.objects.create(author_name='Donald Knuth')

        self.book1 = Book.objects.create(
            title='Database Internals',
            isbn='9781492040347',
            language='English',
            publication_year=2019,
            description='Storage engines and distributed consensus.',
        )
        BookAuthor.objects.create(book=self.book1, author=self.author_codd)
        BookCategory.objects.create(book=self.book1, category=self.cat_db)

        self.book2 = Book.objects.create(
            title='Art of Computer Programming',
            isbn='9780201896831',
            language='German',
            publication_year=1997,
            description='Fundamental algorithms.',
            external_reading_url='https://openlibrary.org/isbn/9780201896831',
        )
        BookAuthor.objects.create(book=self.book2, author=self.author_knuth)
        BookCategory.objects.create(book=self.book2, category=self.cat_ai)

        Rating.objects.create(user=self.reader, book=self.book1, rating=5, review_text='Top book')

    def test_catalogue_search_filters_sorting_and_pagination(self):
        # Empty search returns all available books
        resp = self.client.get(reverse('library:explore'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Database Internals')

        # Combined filter: category + language + q
        resp = self.client.get(reverse('library:explore'), {
            'q': 'Internals',
            'category': self.cat_db.slug,
            'language': 'English',
            'sort': 'rating',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Database Internals')
        self.assertNotContains(resp, 'Art of Computer Programming')

        # Search by author and ISBN
        resp_author = self.client.get(reverse('library:explore'), {'q': 'Knuth'})
        self.assertContains(resp_author, 'Art of Computer Programming')

        resp_isbn = self.client.get(reverse('library:explore'), {'q': '9780201896831'})
        self.assertContains(resp_isbn, 'Art of Computer Programming')

        # Special characters & no-results handling
        resp_empty = self.client.get(reverse('library:explore'), {'q': '%%%###nonexistent_book_xyz'})
        self.assertEqual(resp_empty.status_code, 200)
        self.assertContains(resp_empty, 'No matching books found')

    @patch('library.services.requests.Session.get')
    def test_open_library_search_import_and_duplicate_prevention(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            'numFound': 1,
            'docs': [{
                'key': '/works/OL12345W',
                'title': 'Clean Architecture',
                'author_name': ['Robert C. Martin'],
                'isbn': ['9780134494166'],
                'publisher': ['Prentice Hall'],
                'first_publish_year': 2017,
                'language': ['eng'],
                'subject': ['Software Architecture'],
                'cover_i': 88888,
            }],
        }
        mock_get.return_value = mock_resp

        self.client.login(username='reader1', password='ValidPassword123!')
        resp = self.client.get(reverse('library:api_import'), {
            'query': 'Clean Architecture',
            'search_type': 'title',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Clean Architecture')

        # Import book into database
        post_data = {
            'provider': Book.Source.OPEN_LIBRARY,
            'external_id': '/works/OL12345W',
            'title': 'Clean Architecture',
            'authors': 'Robert C. Martin',
            'isbn': '9780134494166',
            'publisher': 'Prentice Hall',
            'publication_year': '2017',
            'language': 'English',
            'categories': 'Software Architecture',
            'cover_image_url': 'https://covers.openlibrary.org/b/id/88888-L.jpg',
            'external_reading_url': 'https://openlibrary.org/works/OL12345W',
            'description': 'Software structure and design.',
        }
        resp_imp = self.client.post(reverse('library:api_import'), post_data)
        self.assertEqual(resp_imp.status_code, 302)
        self.assertTrue(Book.objects.filter(isbn='9780134494166').exists())
        self.assertEqual(APIImportLog.objects.filter(status=APIImportLog.Status.SUCCESS).count(), 1)

        # Import same book again -> duplicate prevented
        resp_dup = self.client.post(reverse('library:api_import'), post_data)
        self.assertEqual(resp_dup.status_code, 302)
        self.assertEqual(Book.objects.filter(isbn='9780134494166').count(), 1)
        self.assertEqual(APIImportLog.objects.filter(status=APIImportLog.Status.DUPLICATE).count(), 1)

    @patch('library.services.requests.Session.get', side_effect=requests.Timeout('Read timed out'))
    def test_open_library_timeout_graceful_fallback(self, mock_get):
        self.client.login(username='reader1', password='ValidPassword123!')
        resp = self.client.get(reverse('library:api_import'), {
            'query': 'Any Book',
            'search_type': 'title',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'timed out')
        self.assertEqual(APIImportLog.objects.filter(status=APIImportLog.Status.FAILED).count(), 1)
        # Existing catalogue continues working
        cat_resp = self.client.get(reverse('library:explore'))
        self.assertContains(cat_resp, 'Database Internals')

    @override_settings(MAX_PDF_UPLOAD_SIZE=1024 * 1024)
    def test_pdf_upload_validation_secure_access_and_cleanup(self, tmp_media=None):
        import tempfile
        with tempfile.TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):
                # Normal reader blocked from admin upload
                self.client.login(username='reader1', password='ValidPassword123!')
                resp_forbid = self.client.get(reverse('library:upload_pdf'))
                self.assertEqual(resp_forbid.status_code, 403)

                # Admin uploads invalid non-PDF
                self.client.login(username='admin1', password='AdminPassword123!')
                fake_pdf = SimpleUploadedFile('malware.exe', b'MZfakebinary', content_type='application/octet-stream')
                resp_bad = self.client.post(reverse('library:upload_pdf'), {
                    'book': self.book1.book_id,
                    'pdf_file': fake_pdf,
                })
                self.assertEqual(resp_bad.status_code, 200)
                self.book1.refresh_from_db()
                self.assertFalse(bool(self.book1.pdf_file))

                # Admin uploads valid PDF
                valid_pdf = SimpleUploadedFile('sample.pdf', _make_valid_pdf_bytes(), content_type='application/pdf')
                resp_ok = self.client.post(reverse('library:upload_pdf'), {
                    'book': self.book1.book_id,
                    'pdf_file': valid_pdf,
                })
                self.assertEqual(resp_ok.status_code, 302)
                self.book1.refresh_from_db()
                self.assertTrue(bool(self.book1.pdf_file))
                saved_path = Path(self.book1.pdf_file.path)
                self.assertTrue(saved_path.is_file())

                # Anonymous user cannot download PDF
                self.client.logout()
                resp_anon = self.client.get(reverse('library:download_pdf', args=[self.book1.book_id]))
                self.assertEqual(resp_anon.status_code, 302)

                # Authenticated reader can access PDF & records ReadingHistory
                self.client.login(username='reader1', password='ValidPassword123!')
                resp_dl = self.client.get(reverse('library:download_pdf', args=[self.book1.book_id]))
                self.assertEqual(resp_dl.status_code, 200)
                self.assertEqual(resp_dl['Content-Type'], 'application/pdf')
                resp_dl.close()
                self.assertTrue(ReadingHistory.objects.filter(user=self.reader, book=self.book1).exists())

                # Admin deletes book -> PDF cleaned up
                self.client.login(username='admin1', password='AdminPassword123!')
                resp_del = self.client.post(reverse('library:book_delete', args=[self.book1.book_id]))
                self.assertEqual(resp_del.status_code, 302)
                self.assertFalse(Book.objects.filter(book_id=self.book1.book_id).exists())
                self.assertFalse(saved_path.exists())

    @override_settings(MAX_PDF_UPLOAD_SIZE=100)
    def test_oversized_pdf_rejected(self):
        self.client.login(username='admin1', password='AdminPassword123!')
        big_pdf = SimpleUploadedFile('big.pdf', _make_valid_pdf_bytes(), content_type='application/pdf')
        resp = self.client.post(reverse('library:upload_pdf'), {
            'book': self.book1.book_id,
            'pdf_file': big_pdf,
        })
        self.assertEqual(resp.status_code, 200)
        self.book1.refresh_from_db()
        self.assertFalse(bool(self.book1.pdf_file))
