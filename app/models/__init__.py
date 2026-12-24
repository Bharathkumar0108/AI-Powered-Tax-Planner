"""Database models package.

The shared SQLAlchemy extension instance is initialized here so model
modules can import `db` without creating circular imports.
"""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from app.models.user import User  # noqa: E402, F401
from app.models.income import IncomeDetails  # noqa: E402, F401
from app.models.deduction import DeductionDetails  # noqa: E402, F401
from app.models.chat import ChatMessage, Conversation  # noqa: E402, F401
from app.models.report import TaxReport  # noqa: E402, F401
