from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import UserInterest, UserProfile
from library.models import Category
from reading.models import ReadingList

User = get_user_model()


class AccountsAuthAndProfileTests(TestCase):
    """Covers Stage 7 authentication/RBAC and Stage 8 profile/interest persistence."""

    def setUp(self):
        self.client = Client()
        self.cat_db = Category.objects.create(category_name='Databases', description='DBMS')
        self.cat_ai = Category.objects.create(category_name='Artificial Intelligence', description='AI')
        self.reader = User.objects.create_user(
            username='existingreader',
            email='reader@example.com',
            password='ValidPassword123!',
            role=User.Role.READER,
        )
        UserProfile.objects.update_or_create(user=self.reader, defaults={'full_name': 'Existing Reader'})

        self.admin = User.objects.create_user(
            username='libadmin',
            email='admin@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )

    def test_valid_registration_creates_user_profile_and_default_list(self):
        resp = self.client.post(reverse('accounts:register'), {
            'username': 'newstudent',
            'email': 'NewStudent@Example.com',
            'full_name': 'New Student',
            'password1': 'StrongPass987!',
            'password2': 'StrongPass987!',
        })
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username='newstudent')
        self.assertEqual(user.email, 'newstudent@example.com')
        self.assertEqual(user.role, User.Role.READER)
        self.assertNotEqual(user.password, 'StrongPass987!')  # Password must be hashed
        self.assertTrue(UserProfile.objects.filter(user=user, full_name='New Student').exists())
        self.assertTrue(ReadingList.objects.filter(user=user, list_name='My Favorites').exists())

    def test_duplicate_email_registration_rejected(self):
        resp = self.client.post(reverse('accounts:register'), {
            'username': 'anotheruser',
            'email': 'reader@example.com',
            'password1': 'StrongPass987!',
            'password2': 'StrongPass987!',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='anotheruser').exists())

    def test_invalid_email_rejected(self):
        resp = self.client.post(reverse('accounts:register'), {
            'username': 'bademailuser',
            'email': 'not-an-email',
            'password1': 'StrongPass987!',
            'password2': 'StrongPass987!',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='bademailuser').exists())

    def test_weak_password_rejected(self):
        resp = self.client.post(reverse('accounts:register'), {
            'username': 'weakpassuser',
            'email': 'weak@example.com',
            'password1': '123456',
            'password2': '123456',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='weakpassuser').exists())

    def test_valid_login_and_logout(self):
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'existingreader',
            'password': 'ValidPassword123!',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)

        resp_logout = self.client.post(reverse('accounts:logout'))
        self.assertEqual(resp_logout.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_incorrect_password_denied(self):
        resp = self.client.post(reverse('accounts:login'), {
            'username': 'existingreader',
            'password': 'WrongPassword!',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_anonymous_user_redirected_from_protected_pages(self):
        for url_name in ('accounts:profile', 'dashboard:user_dashboard', 'dashboard:admin_dashboard'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/accounts/login/', resp['Location'])

    def test_normal_user_blocked_from_admin_dashboard(self):
        self.client.login(username='existingreader', password='ValidPassword123!')
        resp = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(resp.status_code, 403)

    def test_admin_user_can_access_admin_dashboard(self):
        self.client.login(username='libadmin', password='AdminPassword123!')
        resp = self.client.get(reverse('dashboard:admin_dashboard'))
        self.assertEqual(resp.status_code, 200)

    def test_profile_and_interests_update_persists(self):
        self.client.login(username='existingreader', password='ValidPassword123!')
        resp = self.client.post(reverse('accounts:profile'), {
            'full_name': 'Updated Reader Name',
            'preferred_language': 'Hindi',
            'bio': 'Interested in relational databases and ML.',
            'categories': [self.cat_db.category_id, self.cat_ai.category_id],
        })
        self.assertEqual(resp.status_code, 302)
        profile = UserProfile.objects.get(user=self.reader)
        self.assertEqual(profile.full_name, 'Updated Reader Name')
        self.assertEqual(profile.preferred_language, 'Hindi')
        self.assertEqual(
            set(UserInterest.objects.filter(user=self.reader).values_list('category_id', flat=True)),
            {self.cat_db.category_id, self.cat_ai.category_id},
        )
