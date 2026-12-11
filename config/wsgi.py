"""
WSGI config for Digital Library.
On Vercel, migrations and collectstatic run on first cold start.
"""

import os
import logging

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

    try:
        from django.core.management import call_command
        call_command('collectstatic', '--noinput', '--clear', verbosity=0)
        logger.info('collectstatic: OK')
    except Exception as exc:
        logger.warning('collectstatic failed: %s', exc)

application = get_wsgi_application()
app = application
