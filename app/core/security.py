import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import IntEnum, StrEnum

import bcrypt
import jwt

from app.core.config import settings

JWT_ALGORITHM = "HS256"

# Tokens are only accepted by the environment that issued them (token_domain_invalid otherwise)
JWT_ISSUER = f"hydro-simulation-{settings.APP_ENV}"

# Compared against when the login user doesn't exist, so a wrong username takes as long as a wrong password
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode("utf-8")


def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(password = pwd_bytes, salt = salt)
    return hashed_password.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    password_byte_enc = plain_password.encode('utf-8')
    if hashed_password is None:
        bcrypt.checkpw(password_byte_enc, _DUMMY_HASH.encode('utf-8'))
        return False
    hashed_password_byte_enc = hashed_password.encode('utf-8')
    return bcrypt.checkpw(password = password_byte_enc, hashed_password = hashed_password_byte_enc)


def generate_opaque_token() -> tuple[str, str]:
    """Random single-use token for links (password reset): returns (token for the email, sha256 hex to store)."""
    token = secrets.token_urlsafe(32)
    return token, hash_opaque_token(token)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


class TokenError(IntEnum):
    """`code` of a 401 response, so the client can tell "refresh and retry" (4013) from "log in again"."""
    TOKEN_NOT_FOUND = 4011              # no bearer token sent
    TOKEN_NO_LONGER_VALID = 4012        # revoked / reused refresh token, or the account is gone
    TOKEN_EXPIRED = 4013                # access token: refresh it. Refresh token: log in again
    TOKEN_BEFORE_VALID = 4014           # nbf / iat in the future
    TOKEN_INVALID_SIGNATURE = 4015      # not signed with our key
    TOKEN_UNEXPECTED_VALUE = 4016       # malformed token or claims
    TOKEN_DOMAIN_INVALID = 4017         # issued by another environment (iss)
    INVALID_TOKEN_TYPE = 4018           # refresh token used as access token, or the other way around
    ORGANIZATION_ACCESS_REVOKED = 4019  # active organization no longer accessible: refresh picks a valid one


class TokenValidationError(Exception):
    def __init__(self, error: TokenError) -> None:
        super().__init__(error.name)
        self.error = error


@dataclass(frozen = True)
class TokenClaims:
    """The claims the backend trusts. Everything else in the token is for the client UI only."""
    user_uid: uuid.UUID
    organization_uid: uuid.UUID | None
    # Login session (refresh token family), lets a password change keep the current session
    session_uid: uuid.UUID
    # Refresh tokens only: the jti, row of refresh_tokens
    token_uid: uuid.UUID | None


def _encode(token_type: TokenType, user_uid: uuid.UUID, organization_uid: uuid.UUID | None, session_uid: uuid.UUID,
            lifetime: timedelta, claims: dict) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + lifetime
    payload = {
        **claims,
        "typ": token_type.value,
        "iss": JWT_ISSUER,
        "sub": str(user_uid),
        "org": str(organization_uid) if organization_uid else None,
        "sid": str(session_uid),
        "iat": now,
        "nbf": now,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm = JWT_ALGORITHM), expires_at


def create_access_token(user_uid: uuid.UUID, organization_uid: uuid.UUID | None, session_uid: uuid.UUID,
                        claims: dict) -> tuple[str, int]:
    """
    Returns (token, expires_in_seconds). `sub`, `org` and `sid` are what the backend trusts (re-validated against
    the database on every request); the extra `claims` (role, permissions, ...) are for the client UI only.
    """
    lifetime = timedelta(minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token, _ = _encode(TokenType.ACCESS, user_uid, organization_uid, session_uid, lifetime, claims)
    return token, int(lifetime.total_seconds())


def create_refresh_token(user_uid: uuid.UUID, organization_uid: uuid.UUID | None, session_uid: uuid.UUID,
                         token_uid: uuid.UUID) -> tuple[str, datetime]:
    """Returns (token, expires_at). `token_uid` is the jti, stored in refresh_tokens by the caller."""
    lifetime = timedelta(days = settings.REFRESH_TOKEN_EXPIRE_DAYS)
    return _encode(TokenType.REFRESH, user_uid, organization_uid, session_uid, lifetime, {"jti": str(token_uid)})


def decode_token(token: str, expected_type: TokenType) -> TokenClaims:
    """Verifies signature, issuer, time claims and type. Raises TokenValidationError with the matching TokenError."""
    # Signature is verified before any claim, so a forged token is always 4015
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms = [JWT_ALGORITHM],
            issuer = JWT_ISSUER,
            options = {"require": ["typ", "iss", "sub", "sid", "iat", "nbf", "exp"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenValidationError(TokenError.TOKEN_EXPIRED)
    except jwt.ImmatureSignatureError:
        raise TokenValidationError(TokenError.TOKEN_BEFORE_VALID)
    except jwt.InvalidSignatureError:
        raise TokenValidationError(TokenError.TOKEN_INVALID_SIGNATURE)
    except jwt.InvalidIssuerError:
        raise TokenValidationError(TokenError.TOKEN_DOMAIN_INVALID)
    except jwt.InvalidTokenError:
        raise TokenValidationError(TokenError.TOKEN_UNEXPECTED_VALUE)

    if payload["typ"] != expected_type.value:
        raise TokenValidationError(TokenError.INVALID_TOKEN_TYPE)
    # Checked after the type, so an access token sent to /auth/refresh is 4018, not "missing jti"
    if expected_type is TokenType.REFRESH and not payload.get("jti"):
        raise TokenValidationError(TokenError.TOKEN_UNEXPECTED_VALUE)

    try:
        return TokenClaims(
            user_uid = uuid.UUID(payload["sub"]),
            organization_uid = uuid.UUID(payload["org"]) if payload.get("org") else None,
            session_uid = uuid.UUID(payload["sid"]),
            token_uid = uuid.UUID(payload["jti"]) if expected_type is TokenType.REFRESH else None,
        )
    except (ValueError, TypeError, AttributeError):
        raise TokenValidationError(TokenError.TOKEN_UNEXPECTED_VALUE)
