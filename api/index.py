"""Vercel Python Serverless Function entry point for Tax Saving Assistant.

Vercel imports the WSGI `app` object from this module for all rewritten routes.
"""

import logging
import os
import sys
import traceback
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

load_dotenv(ROOT_DIR / ".env")

try:
    from app import create_app  # noqa: E402

    # Default to production on Vercel (HTTPS + secure cookies + HSTS).
    _default_env = "production" if os.environ.get("VERCEL") else "development"
    app = create_app(os.environ.get("FLASK_ENV", _default_env))
except Exception as _startup_exc:  # pragma: no cover - serverless diagnostic fallback
    logging.error("Fatal startup error in api/index.py: %s", _startup_exc)
    traceback.print_exc()

    from flask import Flask, jsonify

    _err_type = type(_startup_exc).__name__
    _err_msg = str(_startup_exc)
    # Never expose raw credentials or environment variable values.
    _safe_hint = _err_msg if isinstance(_startup_exc, (ValueError, ModuleNotFoundError)) else (
        "Check Vercel Runtime Logs for the full traceback."
    )

    app = Flask(__name__)

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def _startup_error(path: str):
        return (
            jsonify(
                {
                    "error": "Application startup failed",
                    "type": _err_type,
                    "hint": _safe_hint,
                }
            ),
            500,
        )
