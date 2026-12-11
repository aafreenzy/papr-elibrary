"""
WSGI config for Digital Library.
On Vercel, migrations and collectstatic run on first cold start.
"""

import os
import sys
import logging
from pathlib import Path

# Add backend/ to path so Django apps are importable
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

logger = logging.getLogger(__name__)

if os.getenv('VERCEL'):
    try:
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)
        logger.info('migrate: OK')
    except Exception as exc:
        logger.warning('migrate failed: %s', exc)

if os.getenv('RENDER'):
    # On Render, run migrate + seed on cold start if DB is empty
    try:
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)
        logger.info('migrate: OK')
    except Exception as exc:
        logger.warning('migrate failed: %s', exc)

    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        if User.objects.count() == 0:
            from django.core.management import call_command
            call_command('seed_data', verbosity=0)
            call_command('create_superuser_if_none', verbosity=0)
            logger.info('seed_data + create_superuser_if_none: OK')
        else:
            logger.info('DB already has users — skipping seed.')
    except Exception as exc:
        logger.warning('seed/superuser on startup failed: %s', exc)

    try:
        from django.core.management import call_command
        call_command('collectstatic', '--noinput', '--clear', verbosity=0)
        logger.info('collectstatic: OK')
    except Exception as exc:
        logger.warning('collectstatic failed: %s', exc)

application = get_wsgi_application()
app = application
