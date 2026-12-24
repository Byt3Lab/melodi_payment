from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BasePaymentGateway(ABC):
    """Interface standard pour les adaptateurs de passerelles externes (NotchPay, CinetPay, Stripe, MoMo, etc.)."""

    provider_code: str = ""

    @abstractmethod
    async def initiate_checkout(self, payment: dict[str, Any], provider_config: dict[str, Any]) -> dict[str, Any]:
        """Initialise un paiement en ligne et retourne {'checkout_url': ..., 'external_reference': ...}."""

    @abstractmethod
    async def verify_webhook(
        self,
        headers: dict[str, str],
        raw_body: bytes,
        provider_config: dict[str, Any],
    ) -> bool:
        """Vérifie la signature cryptographique (HMAC / Ed25519) du webhook entrant."""

    @abstractmethod
    async def parse_webhook(self, payload: dict[str, Any], provider_config: dict[str, Any]) -> dict[str, Any]:
        """Normalise un webhook en {'event': 'completed'|'failed'|'refunded', 'payment_id'?, 'external_reference'?, 'amount'?, 'fee_amount'?, 'failure_code'?, 'failure_reason'?}."""


class PaymentGatewayRegistry:
    """Registre central des adaptateurs de passerelles de paiement externes."""

    def __init__(self) -> None:
        self._gateways: dict[str, BasePaymentGateway] = {}

    def register(self, provider_code: str, gateway: BasePaymentGateway) -> None:
        code = str(provider_code or "").strip().upper()
        if not code:
            raise ValueError("provider_code requis pour enregistrer une passerelle.")
        self._gateways[code] = gateway

    def unregister(self, provider_code: str) -> None:
        self._gateways.pop(str(provider_code or "").strip().upper(), None)

    def get(self, provider_code: str) -> BasePaymentGateway | None:
        return self._gateways.get(str(provider_code or "").strip().upper())

    def list_codes(self) -> list[str]:
        return sorted(self._gateways.keys())
