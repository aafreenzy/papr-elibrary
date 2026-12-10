"""
WSGI config for Digital Library.
On Vercel, migrations run here on first cold start since build scripts
are not executed by @vercel/python.
"""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Run migrations automatically on Vercel cold start
if os.getenv('VERCEL'):
    try:
        from django.core.management import call_command
        call_command('migrate', '--noinput', verbosity=0)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning('migrate on startup failed: %s', e)

application = get_wsgi_application()
app = application
