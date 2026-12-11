from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from library.models import Book
from reading.models import ReadingHistory, ReadingList, ReadingListItem

User = get_user_model()


class ReadingListsAndHistoryTests(TestCase):
    """Covers Stage 13 (Personal Reading Lists) and Stage 15 (Reading History & Progress)."""

    def setUp(self):
        self.client = Client()
        self.user1 = User.objects.create_user(username='u1', email='u1@example.com', password='ValidPassword123!')
        self.user2 = User.objects.create_user(username='u2', email='u2@example.com', password='ValidPassword123!')
        self.book = Book.objects.create(title='Clean Code', isbn='9780132350884')
        self.list1 = ReadingList.objects.create(user=self.user1, list_name='Semester 5')
        self.list2 = ReadingList.objects.create(user=self.user2, list_name='Private User2 List')

    def test_create_rename_add_duplicate_and_remove_reading_list(self):
        self.client.login(username='u1', password='ValidPassword123!')

        # Create custom list
        resp = self.client.post(reverse('reading:lists'), {'list_name': 'Weekend Reads'})
        self.assertEqual(resp.status_code, 302)
        weekend = ReadingList.objects.get(user=self.user1, list_name='Weekend Reads')

        # Rename custom list
        resp_ren = self.client.post(reverse('reading:rename_list', args=[weekend.list_id]), {'list_name': 'Top Picks'})
        self.assertEqual(resp_ren.status_code, 302)
        weekend.refresh_from_db()
        self.assertEqual(weekend.list_name, 'Top Picks')

        # Add book to list
        self.client.post(reverse('reading:add_to_list', args=[self.book.book_id]), {'list_id': weekend.list_id})
        self.assertEqual(ReadingListItem.objects.filter(reading_list=weekend, book=self.book).count(), 1)

        # Duplicate add prevented
        self.client.post(reverse('reading:add_to_list', args=[self.book.book_id]), {'list_id': weekend.list_id})
        self.assertEqual(ReadingListItem.objects.filter(reading_list=weekend, book=self.book).count(), 1)

        # Remove book
        self.client.post(reverse('reading:remove_from_list', args=[weekend.list_id, self.book.book_id]))
        self.assertEqual(ReadingListItem.objects.filter(reading_list=weekend, book=self.book).count(), 0)

    def test_user_cannot_access_or_modify_another_users_reading_list(self):
        self.client.login(username='u1', password='ValidPassword123!')
        resp_add = self.client.post(
            reverse('reading:add_to_list', args=[self.book.book_id]),
            {'list_id': self.list2.list_id},
        )
        self.assertEqual(resp_add.status_code, 404)

        resp_rename = self.client.post(
            reverse('reading:rename_list', args=[self.list2.list_id]),
            {'list_name': 'Hacked Name'},
        )
        self.assertEqual(resp_rename.status_code, 404)
        self.list2.refresh_from_db()
        self.assertEqual(self.list2.list_name, 'Private User2 List')

        resp_del = self.client.post(reverse('reading:delete_list', args=[self.list2.list_id]))
        self.assertEqual(resp_del.status_code, 404)
        self.assertTrue(ReadingList.objects.filter(list_id=self.list2.list_id).exists())

    def test_reading_history_transitions_and_validation(self):
        self.client.login(username='u1', password='ValidPassword123!')

        # Reject progress > 100
        self.client.post(reverse('reading:update_progress', args=[self.book.book_id]), {
            'status': ReadingHistory.Status.CURRENTLY_READING,
            'progress_percentage': 120,
        })
        self.assertFalse(ReadingHistory.objects.filter(user=self.user1, book=self.book).exists())

        # Valid currently reading (45%)
        self.client.post(reverse('reading:update_progress', args=[self.book.book_id]), {
            'status': ReadingHistory.Status.CURRENTLY_READING,
            'progress_percentage': 45,
        })
        hist = ReadingHistory.objects.get(user=self.user1, book=self.book)
        self.assertEqual(hist.status, ReadingHistory.Status.CURRENTLY_READING)
        self.assertEqual(hist.progress_percentage, 45)
        self.assertIsNotNone(hist.started_at)
        self.assertIsNone(hist.completed_at)
        self.assertIsNotNone(hist.last_accessed)

        # Complete book -> sets completed_at and 100%
        self.client.post(reverse('reading:update_progress', args=[self.book.book_id]), {
            'status': ReadingHistory.Status.COMPLETED,
            'progress_percentage': 100,
        })
        hist.refresh_from_db()
        self.assertEqual(hist.status, ReadingHistory.Status.COMPLETED)
        self.assertEqual(hist.progress_percentage, 100)
        self.assertIsNotNone(hist.completed_at)
