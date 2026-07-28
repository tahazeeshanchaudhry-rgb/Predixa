"""
auth_routes.py  —  /auth/register and /auth/login endpoints

Mount into api.py with:
    from auth_routes import auth_router
    app.include_router(auth_router)
"""

import sqlite3
import logging

from fastapi import APIRouter, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import Depends

from auth import (
    hash_password,
    verify_password,
    create_access_token,
    RegisterRequest,
    TokenResponse,
    UserOut,
    get_current_user,
)
from db import create_user, get_user_by_username, get_user_by_email

log = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


# ==========================
# REGISTER
# ==========================

@auth_router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new account"
)
def register(body: RegisterRequest):
    """
    Creates a new user account.

    - username must be unique
    - email must be unique
    - password is hashed with bcrypt before storage (never stored plain)
    """

    # Check duplicates
    if get_user_by_username(body.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{body.username}' is already taken"
        )

    if get_user_by_email(body.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Email '{body.email}' is already registered"
        )

    if len(body.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters"
        )

    try:
        user_id = create_user(
            username=body.username,
            email=body.email,
            password_hash=hash_password(body.password),
        )
    except Exception as e:
        log.error(f"Registration failed: {e}")
        raise HTTPException(status_code=500, detail="Registration failed")

    log.info(f"New user registered: {body.username} (id={user_id})")

    return {
        "id":       user_id,
        "username": body.username,
        "email":    body.email,
        "plan":     "free",
    }


# ==========================
# LOGIN
# ==========================

@auth_router.post(
    "/login",
    response_model=TokenResponse,
    summary="Get access token"
)
def login(form: OAuth2PasswordRequestForm = Depends()):
    """
    OAuth2 password flow.
    Returns a signed JWT access token valid for ACCESS_TOKEN_EXPIRE_MINUTES.

    Use the token as:
        Authorization: Bearer <token>
    on all protected endpoints.
    """

    # Accept either username or email in the 'username' field
    user = get_user_by_username(form.username)
    if user is None:
        user = get_user_by_email(form.username)

    if user is None or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(data={"sub": user["username"]})

    log.info(f"User logged in: {user['username']}")

    return {
        "access_token": token,
        "token_type":   "bearer",
    }


# ==========================
# ME (verify token works)
# ==========================

@auth_router.get(
    "/me",
    response_model=UserOut,
    summary="Get current user info"
)
def me(user=Depends(get_current_user)):
    """Returns the authenticated user's profile. Useful for frontend token validation."""
    return {
        "id":       user["id"],
        "username": user["username"],
        "email":    user["email"],
        "plan":     user["plan"],
    }
