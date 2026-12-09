from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from library.models import Author, Book, Category

User = get_user_model()


class AdminAndSeedTests(TestCase):
    """Verifies repeatable seed_data command and Django Admin CRUD operations."""

    def test_seed_data_is_idempotent(self):
        call_command('seed_data')
        counts_first = (
            Category.objects.count(),
            Author.objects.count(),
            Book.objects.count(),
            User.objects.count(),
        )
        call_command('seed_data')
        counts_second = (
            Category.objects.count(),
            Author.objects.count(),
            Book.objects.count(),
            User.objects.count(),
        )
        self.assertEqual(counts_first, counts_second)
        self.assertGreaterEqual(counts_first[2], 18)

    def test_admin_panel_crud_workflow(self):
        admin_user = User.objects.create_superuser(
            username='superadmin',
            email='superadmin@example.com',
            password='AdminPassword123!',
            role=User.Role.ADMIN,
        )
        client = Client()
        self.assertTrue(client.login(username='superadmin', password='AdminPassword123!'))

        # View book list in Django Admin
        resp = client.get(reverse('admin:library_book_changelist'))
        self.assertEqual(resp.status_code, 200)

        # Create Category via Django Admin
        cat_add_url = reverse('admin:library_category_add')
        resp = client.post(cat_add_url, {
            'category_name': 'Quantum Computing',
            'slug': 'quantum-computing',
            'description': 'Quantum algorithms and hardware.',
        })
        self.assertEqual(resp.status_code, 302)
        cat = Category.objects.get(category_name='Quantum Computing')

        # Update Category via Django Admin
        cat_change_url = reverse('admin:library_category_change', args=[cat.category_id])
        resp = client.post(cat_change_url, {
            'category_name': 'Quantum Computing',
            'slug': 'quantum-computing',
            'description': 'Updated description.',
        })
        self.assertEqual(resp.status_code, 302)
        cat.refresh_from_db()
        self.assertEqual(cat.description, 'Updated description.')

        # Delete Category via Django Admin
        cat_del_url = reverse('admin:library_category_delete', args=[cat.category_id])
        resp = client.post(cat_del_url, {'post': 'yes'})
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Category.objects.filter(category_id=cat.category_id).exists())
