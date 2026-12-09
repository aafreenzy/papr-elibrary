import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import Client, TestCase
from django.urls import reverse

from library.models import Book, Category
from reading.models import ReadingList
from reviews.models import Rating

User = get_user_model()


class SecurityValidationAndPerformanceTests(TestCase):
    """Covers Stage 23 security hardening, input validation, CSRF, XSS, SQLi, and pagination."""

    def setUp(self):
        self.reader = User.objects.create_user(
            username='sec_reader',
            email='sec_reader@example.com',
            password='ValidPassword123!',
            role=User.Role.READER,
        )
        self.other_reader = User.objects.create_user(
            username='sec_other',
            email='sec_other@example.com',
            password='ValidPassword123!',
            role=User.Role.READER,
        )
        self.book = Book.objects.create(title='Security Engineering', isbn='9781119642787')
        self.other_list = ReadingList.objects.create(user=self.other_reader, list_name='Other Private List')

    def test_sql_injection_payload_in_search_is_safely_parameterized(self):
        client = Client()
        payloads = ["' OR '1'='1", "'; DROP TABLE books; --", '" UNION SELECT * FROM users --']
        for payload in payloads:
            resp = client.get(reverse('library:explore'), {'q': payload})
            self.assertEqual(resp.status_code, 200)
        self.assertTrue(Book.objects.filter(book_id=self.book.book_id).exists())

    def test_xss_payload_is_html_escaped_in_templates(self):
        client = Client()
        client.login(username='sec_reader', password='ValidPassword123!')
        xss_text = "<script>alert('xss')</script>"
        client.post(reverse('reviews:submit_rating', args=[self.book.book_id]), {
            'rating': 5,
            'review_text': xss_text,
        })
        resp = client.get(reverse('library:book_detail', args=[self.book.book_id]))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "<script>alert('xss')</script>")
        self.assertContains(resp, "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;")

    def test_csrf_protection_enforced_on_state_changing_posts(self):
        csrf_client = Client(enforce_csrf_checks=True)
        resp = csrf_client.post(reverse('accounts:login'), {
            'username': 'sec_reader',
            'password': 'ValidPassword123!',
        })
        self.assertEqual(resp.status_code, 403)

    def test_unauthorized_admin_routes_and_other_user_records_blocked(self):
        client = Client()
        client.login(username='sec_reader', password='ValidPassword123!')
        for route in (
            reverse('dashboard:admin_dashboard'),
            reverse('dashboard:manage_users'),
            reverse('library:manage_books'),
            reverse('library:book_create'),
            reverse('reviews:moderate'),
        ):
            self.assertEqual(client.get(route).status_code, 403)

        # Cross-user reading list modification blocked
        resp = client.post(reverse('reading:delete_list', args=[self.other_list.list_id]))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(ReadingList.objects.filter(list_id=self.other_list.list_id).exists())

    def test_large_catalogue_pagination_limits_page_size(self):
        Book.objects.bulk_create([
            Book(title=f'Paginated Book {i:02d}', language='English') for i in range(30)
        ])
        client = Client()
        resp_p1 = client.get(reverse('library:explore'))
        resp_p2 = client.get(reverse('library:explore'), {'page': 2})
        self.assertEqual(resp_p1.status_code, 200)
        self.assertEqual(resp_p2.status_code, 200)
        self.assertEqual(len(resp_p1.context['page_obj'].object_list), 12)
        self.assertEqual(len(resp_p2.context['page_obj'].object_list), 12)

    @patch('core.views._get_db_info', side_effect=OperationalError('Simulated DB outage'))
    def test_landing_handles_db_connection_error_gracefully(self, _mock_db):
        client = Client()
        resp = client.get(reverse('core:landing'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['db_version'], 'Unavailable')
