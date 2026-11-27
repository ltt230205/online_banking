"""Dependency dùng chung của FastAPI."""

from app.api.dependencies.auth import get_current_user, require_roles
from app.api.dependencies.database import get_db

__all__ = ["get_current_user", "get_db", "require_roles"]
