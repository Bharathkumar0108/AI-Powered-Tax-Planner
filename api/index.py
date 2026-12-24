"""Vercel Python Serverless Function entry point for Tax Saving Assistant.

Vercel imports the WSGI `app` object from this module for all rewritten routes.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

from app import create_app  # noqa: E402

# Default to production on Vercel (HTTPS + secure cookies + HSTS).
_default_env = "production" if os.environ.get("VERCEL") else "development"
app = create_app(os.environ.get("FLASK_ENV", _default_env))
