from __future__ import annotations

import uuid
from datetime import UTC, datetime

import allure
import jwt
import pytest

from app.modules.auth.crypto import (
    PasswordHasher,
    TokenService,
    constant_time_equals,
    generate_opaque_token,
    hash_opaque_token,
)
from app.modules.rbac.constants import RoleCode
from app.ports.clock import MutableTestClock


@pytest.mark.unit
@allure.feature("Auth / Cryptography & JWT")
class TestCryptoAndTokens:
    @allure.id("TC-AUTH-006")
    def test_argon2id_hash_and_verify(self) -> None:
        hasher = PasswordHasher()
        encoded = hasher.hash("V@ultFinGate#2026!")
        assert encoded.startswith("$argon2id$")
        assert hasher.verify("V@ultFinGate#2026!", encoded) is True
        assert hasher.verify("WrongPass#2026!", encoded) is False

    @allure.id("TC-AUTH-006")
    def test_opaque_token_and_constant_time_compare(self) -> None:
        tok1 = generate_opaque_token()
        tok2 = generate_opaque_token()
        assert len(tok1) >= 32
        assert tok1 != tok2
        h1 = hash_opaque_token(tok1)
        assert len(h1) == 64
        assert constant_time_equals(h1, hash_opaque_token(tok1)) is True
        assert constant_time_equals(h1, hash_opaque_token(tok2)) is False

    @allure.id("TC-AUTH-008")
    @pytest.mark.parametrize(
        ("elapsed_seconds", "should_pass"),
        [
            (899, True),  # TTL - 1s
            (900, False),  # Exact TTL boundary
            (901, False),  # TTL + 1s
        ],
    )
    def test_access_jwt_ttl_boundaries(self, elapsed_seconds: int, should_pass: bool) -> None:
        clock = MutableTestClock(datetime(2026, 12, 24, 10, 0, 0, tzinfo=UTC))
        service = TokenService(secret_key="x" * 48)
        user_id = uuid.uuid4()
        token, jti, _ = service.issue_access_token(
            user_id=user_id,
            role=RoleCode.CLIENT,
            now=clock.now(),
            ttl_seconds=900,
        )
        clock.advance(elapsed_seconds)
        if should_pass:
            claims = service.decode_access_token(token, now=clock.now())
            assert claims.sub == user_id
            assert claims.jti == jti
            assert claims.role == RoleCode.CLIENT
        else:
            with pytest.raises(ValueError, match="EXPIRED"):
                service.decode_access_token(token, now=clock.now())

    @allure.id("TC-AUTH-009")
    def test_jwt_rejects_alg_none_and_tampered_signature(self) -> None:
        clock = MutableTestClock()
        service = TokenService(secret_key="x" * 48)
        user_id = uuid.uuid4()
        valid_token, _, _ = service.issue_access_token(
            user_id=user_id, role=RoleCode.CLIENT, now=clock.now(), ttl_seconds=900
        )

        # Unsigned alg=none forgery attempt
        alg_none = jwt.encode(
            {"sub": str(user_id), "role": "Admin", "exp": int(clock.now().timestamp()) + 900},
            key="",
            algorithm="none",
        )
        with pytest.raises(ValueError):
            service.decode_access_token(alg_none, now=clock.now())

        # Tampered payload/signature
        parts = valid_token.split(".")
        tampered = f"{parts[0]}.{parts[1]}.tamperedSignature"
        with pytest.raises(ValueError):
            service.decode_access_token(tampered, now=clock.now())
