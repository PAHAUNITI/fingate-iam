from __future__ import annotations

import io
import secrets
from dataclasses import dataclass

import pyotp
import qrcode
import qrcode.image.svg
from pyotp.totp import TOTP

RECOVERY_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


@dataclass(frozen=True, slots=True)
class TotpSetupBundle:
    secret: str
    otpauth_uri: str
    qr_svg: str


class MfaService:
    """TOTP (RFC 6238) and one-time recovery codes service."""

    ISSUER: str = "FinGate IAM"

    def create_setup_bundle(self, email: str) -> TotpSetupBundle:
        secret = pyotp.random_base32()
        uri = TOTP(secret).provisioning_uri(name=email, issuer_name=self.ISSUER)
        img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage)
        buf = io.BytesIO()
        img.save(buf)
        svg = buf.getvalue().decode("utf-8")
        return TotpSetupBundle(secret=secret, otpauth_uri=uri, qr_svg=svg)

    def verify_totp(self, secret: str, code: str) -> bool:
        cleaned = code.strip()
        if len(cleaned) != 6 or not cleaned.isdigit():
            return False
        return TOTP(secret).verify(cleaned, valid_window=1)

    def generate_recovery_codes(self, count: int = 8) -> list[str]:
        codes: list[str] = []
        for _ in range(count):
            left = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
            right = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4))
            codes.append(f"{left}-{right}")
        return codes
