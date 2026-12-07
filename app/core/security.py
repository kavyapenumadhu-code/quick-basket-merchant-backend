
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

password_hash = PasswordHash.recommended()


# -------------------------------
# Password Hashing
# -------------------------------

def hash_password(password: str):
    return password_hash.hash(password)


# -------------------------------
# Password Verification
# -------------------------------

def verify_password(password: str, hashed_password: str):
    return password_hash.verify(password, hashed_password)


# -------------------------------
# JWT Token Generation
# -------------------------------

def create_access_token(data: dict):

    now = datetime.now(timezone.utc)

    payload = data.copy()

    payload.update({
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )
    })

    token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )

    return token


# -------------------------------
# JWT Token Verification
# -------------------------------

def verify_access_token(token: str):

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM]
        )

        return payload

    except jwt.PyJWTError:
        return None
