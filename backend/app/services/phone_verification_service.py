import asyncio
import json
import re
from dataclasses import dataclass

import structlog

from app.config import settings

logger = structlog.get_logger()


@dataclass
class PhoneVerificationResult:
    ok: bool
    verified: bool
    matches_claimed_phone: bool
    reason: str
    firebase_uid: str | None = None
    token_phone_digits: str | None = None


class PhoneVerificationService:
    """Verifies phone *ownership* via a Firebase Auth phone-OTP ID token.

    This proves the caller currently controls the SIM behind a phone number --
    it does NOT confirm a mobile-money wallet name-match or detect a recent
    SIM swap. Those need a telco/aggregator KYC partnership; see
    docs/production-deploy.md for what this service does and does not cover.

    Disabled by default. Nothing here runs, and firebase_admin is never
    initialized, unless FIREBASE_PHONE_VERIFICATION_ENABLED=true and a valid
    service account is configured.
    """

    def __init__(self):
        self._app = None
        self._init_attempted = False
        self._init_error: str | None = None

    def is_enabled(self) -> bool:
        return bool(settings.FIREBASE_PHONE_VERIFICATION_ENABLED and settings.FIREBASE_SERVICE_ACCOUNT_JSON)

    def _ensure_app(self):
        if self._app is not None or self._init_attempted:
            return
        self._init_attempted = True
        try:
            import firebase_admin
            from firebase_admin import credentials

            raw = settings.FIREBASE_SERVICE_ACCOUNT_JSON.strip()
            cert = json.loads(raw) if raw.startswith("{") else raw
            cred = credentials.Certificate(cert)
            self._app = firebase_admin.initialize_app(cred, name="fraudsense-phone-verify")
        except Exception as e:
            self._init_error = str(e)
            logger.error("firebase_init_failed", error=str(e))

    @staticmethod
    def _digits(value: str) -> str:
        return re.sub(r"\D", "", value or "")

    async def verify_phone_ownership(self, id_token: str, claimed_phone: str) -> PhoneVerificationResult:
        if not self.is_enabled():
            return PhoneVerificationResult(
                ok=False, verified=False, matches_claimed_phone=False,
                reason="Phone OTP verification is not enabled on this deployment.",
            )

        self._ensure_app()
        if self._app is None:
            return PhoneVerificationResult(
                ok=False, verified=False, matches_claimed_phone=False,
                reason=f"Firebase is not configured correctly: {self._init_error or 'unknown error'}",
            )

        try:
            from firebase_admin import auth as fb_auth

            decoded = await asyncio.to_thread(fb_auth.verify_id_token, id_token, app=self._app)
        except Exception as e:
            logger.warning("phone_token_verify_failed", error=str(e))
            return PhoneVerificationResult(
                ok=True, verified=False, matches_claimed_phone=False,
                reason=f"Phone OTP token is invalid or expired: {str(e)[:120]}",
            )

        token_phone = decoded.get("phone_number") or ""
        token_digits = self._digits(token_phone)
        claimed_digits = self._digits(claimed_phone)
        # Compare the last 9 digits (national significant number) so country-code
        # / leading-zero formatting differences between the token and the form
        # input don't cause a false mismatch.
        matches = bool(token_digits) and bool(claimed_digits) and token_digits[-9:] == claimed_digits[-9:]

        return PhoneVerificationResult(
            ok=True,
            verified=True,
            matches_claimed_phone=matches,
            reason="Phone ownership verified." if matches else "Verified token phone does not match the submitted phone number.",
            firebase_uid=decoded.get("uid"),
            token_phone_digits=token_digits or None,
        )


phone_verification_service = PhoneVerificationService()
