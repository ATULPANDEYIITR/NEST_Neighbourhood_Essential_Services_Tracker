"""Production WSGI entry point serving the API and browser application."""

from app.api import create_app
from app.static import StaticFiles

application = StaticFiles(create_app())
