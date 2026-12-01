"""WSGI entry point (HTTP only, no WebSockets). Prefer ucab.asgi with Daphne."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ucab.settings")
application = get_wsgi_application()
