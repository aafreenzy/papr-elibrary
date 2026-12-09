"""
Core app configuration.
Ensures SQLite enforces foreign key constraints on every database connection.
"""

from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _activate_sqlite_foreign_keys(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA foreign_keys = ON;')


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        connection_created.connect(_activate_sqlite_foreign_keys)
