import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

import requests
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import UnauthorizedException
from app.db.session import get_db
from app.enums.affiliation_role import AffiliationRole
from app.enums.role import Role
from app.models.member import Member
from app.repositories.member import MemberRepository

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer()


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(payload: dict[str, Any]) -> str:
    data = payload.copy()
    data["exp"] = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        raise UnauthorizedException()


@lru_cache(maxsize=1)
def _get_keycloak_jwks() -> dict[str, Any]:
    response = requests.get(settings.KEYCLOAK_JWKS_URL, timeout=5)
    response.raise_for_status()
    return response.json()


def _find_keycloak_signing_key(kid: str | None) -> dict[str, Any] | None:
    for key in _get_keycloak_jwks().get("keys", []):
        if key.get("kid") == kid and key.get("use") == "sig":
            return key
    return None


def _is_keycloak_token(token: str) -> bool:
    if not settings.KEYCLOAK_ISSUER:
        return False
    try:
        return jwt.get_unverified_claims(token).get("iss") == settings.KEYCLOAK_ISSUER
    except JWTError:
        return False


def _decode_keycloak_token(token: str) -> dict[str, Any]:
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        key = _find_keycloak_signing_key(kid)
        if key is None:
            # Keycloak이 서명 키를 교체했을 수 있어 공개키를 한 번 다시 받는다.
            _get_keycloak_jwks.cache_clear()
            key = _find_keycloak_signing_key(kid)
        if key is None:
            raise UnauthorizedException()
        # Keycloak 액세스 토큰의 aud는 서비스가 아니라 "account"라서 aud 대신 azp로 대상 서비스를 확인한다.
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=settings.KEYCLOAK_ISSUER,
            options={"verify_aud": False},
        )
    except (JWTError, requests.RequestException):
        raise UnauthorizedException()
    if (
        claims.get("azp") != settings.KEYCLOAK_CLIENT_ID
        or claims.get("email_verified") is not True
        or not claims.get("email")
    ):
        raise UnauthorizedException()
    return claims


def _get_or_create_keycloak_member(claims: dict[str, Any], db: Session) -> Member:
    repo = MemberRepository(db)
    email = claims["email"]
    member = repo.find_by_email(email)
    if member is not None:
        return member

    # 이름이 성 → 이름 순서인 한국어·베트남어 이름에 맞춘다.
    name = " ".join(
        part for part in (claims.get("family_name"), claims.get("given_name")) if part
    )
    try:
        return repo.create(
            email=email,
            # SSO 회원은 비밀번호로 로그인하지 않으므로 아무도 모르는 값으로 채운다.
            password=hash_password(secrets.token_urlsafe(32)),
            name=name or email,
            affiliation=None,
            affiliation_role=AffiliationRole.TEACHER,
            role=Role.NORMAL,
        )
    except IntegrityError:
        # 첫 접속 때 동시에 들어온 요청이 먼저 만든 경우
        db.rollback()
        member = repo.find_by_email(email)
        if member is None:
            raise
        return member


def get_current_member(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Member:
    if _is_keycloak_token(credentials.credentials):
        claims = _decode_keycloak_token(credentials.credentials)
        return _get_or_create_keycloak_member(claims, db)

    payload = _decode_token(credentials.credentials)
    member_id = payload.get("sub")
    if member_id is None:
        raise UnauthorizedException()
    member = db.get(Member, int(member_id))
    if member is None:
        raise UnauthorizedException()
    return member
