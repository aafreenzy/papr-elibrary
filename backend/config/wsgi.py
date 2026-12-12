"""
WSGI config for Digital Library.
Startup tasks (migrate, seed) run AFTER get_wsgi_application()
so the app registry is fully loaded before management commands execute.
"""

import os
import sys
import logging
from pathlib import Path

# Add backend/ to path so Django apps are importable
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

from django.core.wsgi import get_wsgi_application

# IMPORTANT: app registry must be ready before any management commands
application = get_wsgi_application()
app = application

logger = logging.getLogger(__name__)

# --- Render startup tasks ---
if os.getenv('RENDER'):
    try:
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)
        logger.info('Render: migrate OK')
    except Exception as exc:
        logger.warning('Render: migrate failed: %s', exc)

    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if User.objects.count() == 0:
            from django.core.management import call_command
            call_command('seed_data', verbosity=0)
            call_command('create_superuser_if_none', verbosity=0)
            logger.info('Render: seed + superuser OK')
        else:
            logger.info('Render: DB has users — skipping seed')
    except Exception as exc:
        logger.warning('Render: seed/superuser failed: %s', exc)

# --- Vercel startup tasks ---
if os.getenv('VERCEL'):
    try:
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)
        logger.info('Vercel: migrate OK')
    except Exception as exc:
        logger.warning('Vercel: migrate failed: %s', exc)
