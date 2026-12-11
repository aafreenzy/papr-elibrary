"""
Creates a default superuser on first deploy if no admin user exists yet.
Credentials are read from environment variables — never hardcoded.
Safe to run multiple times (idempotent).
"""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = 'Creates a default superuser from env vars if none exists yet.'

    def handle(self, *args, **options):
        from accounts.models import UserProfile

        username = os.getenv('DJANGO_SUPERUSER_USERNAME', 'superadmin')
        email = os.getenv('DJANGO_SUPERUSER_EMAIL', 'superadmin@papr.com')
        password = os.getenv('DJANGO_SUPERUSER_PASSWORD', '')

        if not password:
            self.stdout.write(self.style.WARNING(
                'DJANGO_SUPERUSER_PASSWORD not set — skipping superuser creation.'
            ))
            return

        if User.objects.filter(email=email).exists():
            self.stdout.write(f'Superuser {email} already exists — skipping.')
            return

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        user.role = User.Role.ADMIN
        user.save(update_fields=['role'])
        UserProfile.objects.update_or_create(
            user=user,
            defaults={'full_name': 'Site Admin', 'onboarding_completed': True},
        )
        self.stdout.write(self.style.SUCCESS(f'Superuser created: {email}'))
