import io
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from accounts.models import UserInterest, UserProfile
from library.models import Book, Category
from reading.models import ReadingHistory, ReadingList
from reviews.models import Rating

User = get_user_model()


def _make_valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class PAPRPlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_data', '--skip-users')

    def test_seeded_catalogue_has_at_least_60_books(self):
        self.assertGreaterEqual(Book.objects.filter(is_personal=False).count(), 60)
        self.assertGreaterEqual(Category.objects.count(), 12)

    def test_registration_stores_phone_and_hashed_password_and_redirects_to_onboarding(self):
        resp = self.client.post(reverse('accounts:register'), {
            'full_name': 'Alex Reader',
            'username': 'alexreader',
            'email': 'alex@example.com',
            'phone_number': '+91 9876543210',
            'password1': 'StrongPass!234',
            'password2': 'StrongPass!234',
        })
        self.assertRedirects(resp, reverse('accounts:onboarding'))
        user = User.objects.get(username='alexreader')
        self.assertNotEqual(user.password, 'StrongPass!234')
        self.assertTrue(user.password.startswith('pbkdf2_'))
        self.assertEqual(user.profile.full_name, 'Alex Reader')
        self.assertEqual(user.profile.phone_number, '+91 9876543210')
        self.assertTrue(ReadingList.objects.filter(user=user, list_name='My Favorites').exists())

    def test_login_with_email_and_remember_me(self):
        user = User.objects.create_user(
            username='samreader',
            email='sam@example.com',
            password='StrongPass!234',
        )
        UserProfile.objects.update_or_create(user=user, defaults={'full_name': 'Sam Reader', 'onboarding_completed': True})
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'sam@example.com',
            'password': 'StrongPass!234',
            'remember_me': 'on',
        })
        self.assertRedirects(resp, reverse('dashboard:user_dashboard'))

    @override_settings(GOOGLE_OAUTH_CLIENT_ID='', GOOGLE_OAUTH_CLIENT_SECRET='')
    def test_google_login_unconfigured_graceful_redirect(self):
        resp = self.client.get(reverse('accounts:google_login'))
        self.assertRedirects(resp, reverse('accounts:login'))

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id',
        GOOGLE_OAUTH_CLIENT_SECRET='test-secret',
    )
    @patch('accounts.views.requests.get')
    @patch('accounts.views.requests.post')
    def test_google_oauth_callback_creates_user_and_redirects_to_onboarding(self, mock_post, mock_get):
        session = self.client.session
        session['google_oauth_state'] = 'valid-state-token'
        session.save()

        token_resp = MagicMock()
        token_resp.json.return_value = {'access_token': 'fake-access-token'}
        mock_post.return_value = token_resp

        userinfo_resp = MagicMock()
        userinfo_resp.json.return_value = {
            'sub': 'google-uid-999',
            'email': 'guser@example.com',
            'name': 'Jordan Taylor',
        }
        mock_get.return_value = userinfo_resp

        resp = self.client.get(
            reverse('accounts:google_callback'),
            {'state': 'valid-state-token', 'code': 'auth-code-123'},
        )
        self.assertRedirects(resp, reverse('accounts:onboarding'))
        user = User.objects.get(email='guser@example.com')
        self.assertEqual(user.profile.full_name, 'Jordan Taylor')
        self.assertEqual(user.profile.google_id, 'google-uid-999')

    def test_onboarding_saves_preferences_and_goal_and_powers_recommendations(self):
        user = User.objects.create_user(username='onboardu', email='onboard@example.com', password='StrongPass!234')
        UserProfile.objects.update_or_create(user=user, defaults={'full_name': 'Onboard User'})
        self.client.force_login(user)

        cats = list(Category.objects.all()[:2])
        resp = self.client.post(reverse('accounts:onboarding'), {
            'categories': [c.category_id for c in cats],
            'annual_reading_goal': '24',
        })
        self.assertRedirects(resp, reverse('recommendations:for_you'))
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.onboarding_completed)
        self.assertEqual(user.profile.annual_reading_goal, 24)
        self.assertEqual(UserInterest.objects.filter(user=user).count(), 2)

        for_you_resp = self.client.get(reverse('recommendations:for_you'))
        self.assertEqual(for_you_resp.status_code, 200)
        self.assertTrue(len(for_you_resp.context['recommendations']) > 0)

    def test_personal_pdf_upload_is_private_to_owner_and_readable(self):
        owner = User.objects.create_user(username='pdfowner', email='owner@example.com', password='StrongPass!234')
        other = User.objects.create_user(username='otheruser', email='other@example.com', password='StrongPass!234')
        UserProfile.objects.update_or_create(user=owner, defaults={'onboarding_completed': True})
        UserProfile.objects.update_or_create(user=other, defaults={'onboarding_completed': True})

        self.client.force_login(owner)
        pdf_file = SimpleUploadedFile('notes.pdf', _make_valid_pdf_bytes(), content_type='application/pdf')
        resp = self.client.post(reverse('library:user_upload_pdf'), {
            'title': 'My Private Study Notes',
            'author_name': 'Self',
            'pdf_file': pdf_file,
        })
        self.assertRedirects(resp, reverse('library:user_upload_pdf'))

        personal_book = Book.objects.get(title='My Private Study Notes')
        self.assertTrue(personal_book.is_personal)
        self.assertEqual(personal_book.uploaded_by, owner)

        # Owner can open reader and save bookmark
        read_resp = self.client.post(reverse('library:read_book', args=[personal_book.book_id]), {
            'current_page': 12,
            'progress_percentage': 45,
        })
        self.assertRedirects(read_resp, reverse('library:read_book', args=[personal_book.book_id]))
        history = ReadingHistory.objects.get(user=owner, book=personal_book)
        self.assertEqual(history.current_page, 12)
        self.assertEqual(history.progress_percentage, 45)

        # Excluded from public explore (check both total_matches and unfiltered list)
        explore_resp = self.client.get(reverse('library:explore'), {'q': 'My Private Study Notes'})
        self.assertEqual(explore_resp.context['total_matches'], 0)
        self.assertContains(explore_resp, 'No matching books found')

        # Another user cannot view detail, reader, or download PDF
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('library:book_detail', args=[personal_book.book_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('library:read_book', args=[personal_book.book_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('library:download_pdf', args=[personal_book.book_id])).status_code, 404)

    def test_quick_log_already_read_marks_completed_and_saves_rating(self):
        user = User.objects.create_user(username='quicklogger', email='quick@example.com', password='StrongPass!234')
        UserProfile.objects.update_or_create(user=user, defaults={'onboarding_completed': True})
        book = Book.objects.filter(is_personal=False).first()

        self.client.force_login(user)
        resp = self.client.post(reverse('reading:quick_log_read'), {
            'book_id': book.book_id,
            'rating': '5',
            'review_text': 'Loved every chapter.',
            'next': reverse('dashboard:user_dashboard'),
        })
        self.assertRedirects(resp, reverse('dashboard:user_dashboard'))

        hist = ReadingHistory.objects.get(user=user, book=book)
        self.assertEqual(hist.status, ReadingHistory.Status.COMPLETED)
        self.assertEqual(hist.progress_percentage, 100)
        rating = Rating.objects.get(user=user, book=book)
        self.assertEqual(rating.rating, 5)
        self.assertEqual(rating.review_text, 'Loved every chapter.')


class UspDiscoveryTests(TestCase):
    def setUp(self):
        self.cat_sci = Category.objects.create(category_name='Science Fiction', slug='science-fiction')
        self.cat_hist = Category.objects.create(category_name='History', slug='history')
        self.b1 = Book.objects.create(
            title='Dune',
            description='Desert planet politics, ecology, and interstellar spice.',
            external_reading_url='https://openlibrary.org/works/dune',
        )
        self.b1.categories.add(self.cat_sci)
        self.b2 = Book.objects.create(
            title='Children of Dune',
            description='Sequel on the desert planet Arrakis with interstellar spice.',
            pdf_file='books/pdfs/children_of_dune.pdf',
        )
        self.b2.categories.add(self.cat_sci)
        self.b3 = Book.objects.create(
            title='Sapiens',
            description='A brief history of humankind and ancient empires.',
        )
        self.b3.categories.add(self.cat_hist)

    def test_guest_instant_taste_matcher_works_without_login(self):
        resp = self.client.get(reverse('recommendations:for_you'), {'seed': [self.b1.book_id]})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Instant Taste Matcher')
        self.assertContains(resp, 'Why this book')
        recs = resp.context['recommendations']
        self.assertTrue(len(recs) >= 1)
        self.assertEqual(recs[0].book.book_id, self.b2.book_id)

    def test_book_matcher_returns_ranked_lookalikes(self):
        resp = self.client.get(reverse('recommendations:book_matcher'), {'book': self.b1.book_id})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Book Matcher')
        matches = resp.context['matches']
        self.assertEqual(matches[0]['book'].book_id, self.b2.book_id)

    def test_dashboard_includes_reader_dna_profile(self):
        user = User.objects.create_user(username='dnareader', email='dna@example.com', password='Password123!')
        from accounts.models import UserInterest
        from reviews.models import Rating
        UserInterest.objects.create(user=user, category=self.cat_sci)
        Rating.objects.create(user=user, book=self.b1, rating=5)
        self.client.force_login(user)

        resp = self.client.get(reverse('dashboard:user_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('reader_dna', resp.context)
        self.assertIn('Science Fiction', resp.context['reader_dna']['labels'])
        self.assertContains(resp, 'Reader DNA Profile')

    def test_highlights_and_moodboard_workflow(self):
        from reading.models import BookHighlight

        user = User.objects.create_user(username='quoter', email='quoter@example.com', password='Password123!')
        self.client.force_login(user)

        resp = self.client.post(
            reverse('reading:add_highlight', args=[self.b1.book_id]),
            {
                'quote_text': 'Fear is the mind-killer.',
                'note': 'Classic opening mantra',
                'page_number': '12',
                'color': 'amber',
                'mood_tag': 'Inspiring',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Fear is the mind-killer.')
        self.assertContains(resp, '#Inspiring')

        hl = BookHighlight.objects.get(user=user, book=self.b1)
        resp_filter = self.client.get(reverse('reading:highlights'), {'mood': 'Inspiring'})
        self.assertEqual(resp_filter.status_code, 200)
        self.assertContains(resp_filter, 'Fear is the mind-killer.')

        resp_del = self.client.post(reverse('reading:delete_highlight', args=[hl.highlight_id]), follow=True)
        self.assertEqual(resp_del.status_code, 200)
        self.assertFalse(BookHighlight.objects.filter(highlight_id=hl.highlight_id).exists())

    def test_ml_ridge_predictor_predicts_higher_for_preferred_genre_and_renders_in_ui(self):
        from recommendations.engine import MLRatingPredictor
        from reviews.models import Rating

        user = User.objects.create_user(username='mlreader', email='ml@example.com', password='Password123!')
        Rating.objects.create(user=user, book=self.b1, rating=5)  # Sci-Fi
        Rating.objects.create(user=user, book=self.b3, rating=1)  # History

        predictor = MLRatingPredictor(list(Book.objects.all().prefetch_related('authors', 'categories')))
        preds = predictor.predict_for_user(user, target_book_ids=[self.b2.book_id])
        self.assertIn(self.b2.book_id, preds)
        self.assertGreaterEqual(preds[self.b2.book_id], 3.5)
        self.assertLessEqual(preds[self.b2.book_id], 5.0)

        self.client.force_login(user)
        resp_detail = self.client.get(reverse('library:book_detail', args=[self.b2.book_id]))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'ML Predicted for You:')

        resp_fy = self.client.get(reverse('recommendations:for_you'))
        self.assertEqual(resp_fy.status_code, 200)
        self.assertTrue(any(item.predicted_rating is not None for item in resp_fy.context['recommendations']))

    def test_explore_readable_now_filter_and_access_badges(self):
        resp = self.client.get(reverse('library:explore'), {'access': 'readable'})
        self.assertEqual(resp.status_code, 200)
        titles = [b.title for b in resp.context['page_obj'].object_list]
        self.assertIn('Dune', titles)
        self.assertIn('Children of Dune', titles)
        self.assertNotIn('Sapiens', titles)
        self.assertContains(resp, 'PAPR PDF')
        self.assertContains(resp, 'External Read')
