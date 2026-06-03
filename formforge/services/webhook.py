"""Webhook service — fire webhooks on form events."""

import hashlib
import hmac
import json
import time
from typing import Optional

import httpx


class WebhookService:
    """Fire webhooks for form events."""

    async def fire(
        self,
        webhook_url: str,
        event: str,
        payload: dict,
        secret: str = "",
        timeout: int = 10,
    ) -> dict:
        """Fire a webhook.

        Args:
            webhook_url: Target URL.
            event: Event name (e.g., "submission.created").
            payload: Event data.
            secret: Optional HMAC secret for signing.
            timeout: Request timeout in seconds.

        Returns:
            Dict with status, status_code, error.
        """
        body = json.dumps({
            "event": event,
            "timestamp": time.time(),
            "data": payload,
        })

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "FormForge-Webhook/1.0",
            "X-FormForge-Event": event,
        }

        if secret:
            signature = hmac.new(
                secret.encode(),
                body.encode(),
                hashlib.sha256,
            ).hexdigest()
            headers["X-FormForge-Signature"] = f"sha256={signature}"

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(webhook_url, content=body, headers=headers)
                return {
                    "status": "ok" if resp.status_code < 400 else "error",
                    "status_code": resp.status_code,
                    "error": None if resp.status_code < 400 else resp.text[:500],
                }
        except Exception as e:
            return {
                "status": "error",
                "status_code": 0,
                "error": str(e),
            }


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify webhook HMAC signature.

    Args:
        payload: Raw request body.
        signature: X-FormForge-Signature header value.
        secret: Webhook secret.

    Returns:
        True if signature is valid.
    """
    if not signature.startswith("sha256="):
        return False

    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(f"sha256={expected}", signature)
