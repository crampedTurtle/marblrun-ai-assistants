import hashlib
import hmac
import json

import httpx

from ..config import settings


async def fire_interested_webhook(prospect, interaction, classification) -> None:
    if not settings.OUTBOUND_WEBHOOK_URL:
        return
    payload = {
        "event": "prospect.interested",
        "prospect": {
            "external_id": prospect.external_id,
            "name": prospect.name,
            "company": prospect.company,
            "title": prospect.title,
            "email": prospect.email,
            "linkedin_url": prospect.linkedin_url,
            "source": prospect.source,
            "score": getattr(prospect, "score", None),
        },
        "interaction": {
            "id": interaction.id,
            "channel": interaction.channel,
            "content": interaction.content,
            "sequence_name": interaction.sequence_name,
            "sequence_step": interaction.sequence_step,
        },
        "classification": {
            "intent": classification.intent,
            "confidence": classification.confidence,
            "summary": classification.summary,
        },
    }
    headers: dict = {"Content-Type": "application/json"}
    if settings.OUTBOUND_WEBHOOK_SECRET:
        body = json.dumps(payload, separators=(",", ":"))
        sig = hmac.new(
            settings.OUTBOUND_WEBHOOK_SECRET.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        headers["X-Marblrun-Signature"] = f"sha256={sig}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(settings.OUTBOUND_WEBHOOK_URL, json=payload, headers=headers)
    except Exception:
        pass  # non-fatal
