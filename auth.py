"""
auth.py  —  JWT authentication for Smart Business Report API

Handles:
  - Password hashing   (bcrypt via passlib)
  - JWT token creation (python-jose)
  - Current-user dependency for FastAPI route protection

Install:
    pip install python-jose[cryptography] passlib[bcrypt]
"""

import os
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel


# ==========================
# CONFIG  (override via env vars in production)
# ==========================

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-this-secret-in-production-min-32-chars")
ALGORITHM  = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# ==========================
# PASSWORD HASHING
# ==========================

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ==========================
# JWT TOKENS
# ==========================

def create_access_token(data: dict) -> str:
    """
    Creates a signed JWT that expires after ACCESS_TOKEN_EXPIRE_MINUTES.
    data must contain at least {"sub": username_or_email}.
    """
    payload = data.copy()
    expire  = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload.update({"exp": expire})
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Decodes and validates a JWT.
    Raises HTTPException 401 if expired or invalid.
    """
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ==========================
# OAUTH2 SCHEME
# ==========================

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ==========================
# PYDANTIC SCHEMAS
# ==========================

class TokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    expires_in:   int = ACCESS_TOKEN_EXPIRE_MINUTES * 60   # seconds

class RegisterRequest(BaseModel):
    username: str
    email:    str
    password: str

class UserOut(BaseModel):
    id:       int
    username: str
    email:    str
    plan:     str


# ==========================
# CURRENT USER DEPENDENCY
# ==========================

def get_current_user(token: str = Depends(oauth2_scheme)):
    """
    FastAPI dependency — use as:
        @app.post("/analyze")
        def analyze(..., user = Depends(get_current_user)):

    Decodes JWT, loads user from DB.
    Raises 401 if token invalid, 404 if user deleted.
    """
    from db import get_user_by_username   # imported here to avoid circular import

    payload  = decode_token(token)
    username = payload.get("sub")

    if not username:
        raise HTTPException(status_code=401, detail="Token missing subject")

    user = get_user_by_username(username)

    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    return user
