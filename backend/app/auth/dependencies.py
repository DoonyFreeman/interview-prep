"""FastAPI auth dependency: resolve the current user from a Bearer JWT."""
from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.tokens import decode_token, token_matches_account
from app.config import get_settings
from app.database import get_session
from app.models import User
from app.services import auth as auth_service
from app.services import private_hr

_bearer = HTTPBearer(auto_error=True)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> User:
    subject = decode_token(credentials.credentials)
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject"
        )

    user = await auth_service.get_user_by_id(session, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
        )
    return user


def has_account_bound_token(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    user: User = Depends(get_current_user),
) -> bool:
    """Older tokens continue working elsewhere; private notes need a fresh login."""
    return token_matches_account(credentials.credentials, user.created_at)


async def get_interview_material_owner(
    user: User = Depends(get_current_user),
    account_bound: bool = Depends(has_account_bound_token),
    session: AsyncSession = Depends(get_session),
) -> User | None:
    """Resolve a direct interview-only grant after validating the viewer's session."""
    if not account_bound:
        return None
    share = await run_in_threadpool(private_hr.get_interview_share, user.id, user.email, user.created_at)
    if share is None:
        return user
    source = await auth_service.get_user_by_id(session, share.source_user_id)
    if (
        source is None
        or source.email != share.source_email
        or source.created_at != share.source_created_at
    ):
        return None
    return source


async def get_current_admin(user: User = Depends(get_current_user)) -> User:
    """The current user, but only if their email is in ``ADMIN_EMAILS``."""
    if user.email not in get_settings().admin_email_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin only"
        )
    return user
