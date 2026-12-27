from app.core.config import get_settings
from app.core.errors import AppError


def require_pre_auth_environment() -> None:
    """Close a business endpoint outside development until sign-in exists.

    Milestone 2 replaces this with the signed-in user and company membership.
    """
    if get_settings().is_production:
        raise AppError(401, "not_authenticated", "Sign in to continue.")
