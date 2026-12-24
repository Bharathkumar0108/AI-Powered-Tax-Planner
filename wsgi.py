"""Production WSGI entry point for Tax Saving Assistant.

Usage examples:
- Windows / Cross-platform: waitress-serve --listen=127.0.0.1:8000 wsgi:app
- Linux (Gunicorn):         gunicorn --workers 1 --threads 4 --bind 0.0.0.0:8000 wsgi:app
- PythonAnywhere WSGI:      from wsgi import app as application
"""

import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app(os.environ.get("FLASK_ENV", "production"))
