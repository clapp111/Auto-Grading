"""
Keycloak(SSO) 액세스 토큰 검증 테스트.

실행: pytest tests/test_keycloak_auth.py -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jose import jwk, jwt

from app.core import security
from app.core.exceptions import UnauthorizedException
from app.enums.affiliation_role import AffiliationRole
from app.enums.role import Role

ISSUER = "http://localhost:8180/realms/sso-demo"
CLIENT_ID = "grading-web"
EMAIL = "worker1@demo.visafe.test"


def _private_pem(key: rsa.RSAPrivateKey) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def _public_jwk(key: rsa.RSAPrivateKey, kid: str) -> dict:
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return {
        **jwk.construct(public_pem, "RS256").to_dict(),
        "kid": kid,
        "use": "sig",
    }


KEYCLOAK_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWKS = {"keys": [_public_jwk(KEYCLOAK_KEY, "keycloak")]}


def _token(key: rsa.RSAPrivateKey = KEYCLOAK_KEY, **overrides) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "iss": ISSUER,
        "sub": "4f1c2b7e-keycloak-user-id",
        "aud": "account",
        "azp": CLIENT_ID,
        "email": EMAIL,
        "email_verified": True,
        "given_name": "Văn An",
        "family_name": "Nguyễn",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        **overrides,
    }
    return jwt.encode(
        claims, _private_pem(key), algorithm="RS256", headers={"kid": "keycloak"}
    )


@pytest.fixture(autouse=True)
def keycloak_settings(monkeypatch):
    monkeypatch.setattr(security.settings, "KEYCLOAK_ISSUER", ISSUER)
    monkeypatch.setattr(security.settings, "KEYCLOAK_CLIENT_ID", CLIENT_ID)
    with patch.object(security, "_get_keycloak_jwks", return_value=JWKS):
        yield


# ── 토큰 구분 ───────────────────────────────────────────────────


def test_only_tokens_from_configured_realm_are_keycloak_tokens():
    assert security._is_keycloak_token(_token())
    assert not security._is_keycloak_token(
        _token(iss="http://localhost:8180/realms/other")
    )
    assert not security._is_keycloak_token(security.create_access_token({"sub": "1"}))
    assert not security._is_keycloak_token("not-a-jwt")


def test_no_token_is_keycloak_token_when_issuer_is_not_configured(monkeypatch):
    monkeypatch.setattr(security.settings, "KEYCLOAK_ISSUER", "")

    assert not security._is_keycloak_token(_token())


# ── 서명·클레임 검증 ────────────────────────────────────────────


def test_valid_token_is_decoded():
    claims = security._decode_keycloak_token(_token())

    assert claims["email"] == EMAIL


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(
            _token(
                iat=datetime.now(timezone.utc) - timedelta(minutes=10),
                exp=datetime.now(timezone.utc) - timedelta(minutes=5),
            ),
            id="expired",
        ),
        pytest.param(_token(azp="visafe-web"), id="issued-for-another-client"),
        pytest.param(_token(email_verified=False), id="unverified-email"),
        pytest.param(_token(key=OTHER_KEY), id="signed-with-another-key"),
    ],
)
def test_invalid_token_is_rejected(token):
    with pytest.raises(UnauthorizedException):
        security._decode_keycloak_token(token)


# ── 회원 연결 ───────────────────────────────────────────────────


def test_existing_member_is_found_by_email():
    existing = MagicMock()
    with patch.object(security, "MemberRepository") as repo_class:
        repo_class.return_value.find_by_email.return_value = existing

        member = security._get_or_create_keycloak_member(
            security._decode_keycloak_token(_token()), MagicMock()
        )

    assert member is existing
    repo_class.return_value.create.assert_not_called()


def test_first_login_creates_member_with_family_name_first():
    with patch.object(security, "MemberRepository") as repo_class:
        repo = repo_class.return_value
        repo.find_by_email.return_value = None

        security._get_or_create_keycloak_member(
            security._decode_keycloak_token(_token()), MagicMock()
        )

    created = repo.create.call_args.kwargs
    assert created["email"] == EMAIL
    assert created["name"] == "Nguyễn Văn An"
    assert created["affiliation_role"] == AffiliationRole.TEACHER
    assert created["role"] == Role.NORMAL
    assert created["password"].startswith("$2")
