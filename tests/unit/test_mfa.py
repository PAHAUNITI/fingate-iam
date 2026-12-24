from __future__ import annotations

import allure
import pytest
from pyotp.totp import TOTP

from app.modules.auth.mfa import MfaService


@pytest.mark.unit
@allure.feature("Auth / MFA TOTP")
class TestMfaService:
    @allure.id("TC-AUTH-017")
    def test_totp_setup_and_verification(self) -> None:
        service = MfaService()
        bundle = service.create_setup_bundle("client@fingate.local")
        assert len(bundle.secret) >= 16
        assert "FinGate" in bundle.otpauth_uri
        assert "<svg" in bundle.qr_svg

        valid_code = TOTP(bundle.secret).now()
        assert service.verify_totp(bundle.secret, valid_code) is True
        assert service.verify_totp(bundle.secret, "000000") is False or valid_code == "000000"

    @allure.id("TC-AUTH-017")
    def test_recovery_codes_unique_and_formatted(self) -> None:
        service = MfaService()
        codes = service.generate_recovery_codes(8)
        assert len(codes) == 8
        assert len(set(codes)) == 8
        assert all(len(c) >= 8 for c in codes)
