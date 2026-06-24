import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Prospect, Interaction, SuccessfulCopy
from ..schemas import (
    WebhookInteractionRequest, WebhookResponse,
    ClassifyRequest, ClassifyResponse, ClassificationResult,
)
from ..agent_registry import get_registry
from ..services.scoring import update_prospect_score
from ..services.outbound import fire_interested_webhook

router = APIRouter()

_NEXT_STEP_MAP = {
    "interested":    "Move to booked-call sequence — prospect has shown interest.",
    "objection":     "Send objection-handling follow-up via the same channel.",
    "unsubscribe":   "Remove from all active sequences immediately.",
    "question":      "Reply directly answering their question, then re-engage.",
    "out_of_office": "Re-queue outreach for 5 business days from now.",
    "other":         "Review manually — intent unclear.",
}


@router.post("/webhook/interaction", response_model=WebhookResponse)
async def receive_interaction(
    request: WebhookInteractionRequest,
    db: Session = Depends(get_db),
):
    """
    Receive an interaction event from SSE (LinkedIn) or Signal (email).
    Upserts the prospect, stores + embeds the interaction, and classifies
    inbound replies automatically.
    """
    # Upsert prospect
    prospect = db.query(Prospect).filter(Prospect.external_id == request.prospect_external_id).first()
    if not prospect:
        if not request.prospect_name:
            raise HTTPException(
                status_code=422,
                detail="prospect_name is required when creating a new prospect via webhook.",
            )
        prospect = Prospect(
            external_id=request.prospect_external_id,
            source=request.source,
            name=request.prospect_name,
            company=request.prospect_company,
            title=request.prospect_title,
            email=request.prospect_email,
            linkedin_url=request.prospect_linkedin_url,
        )
        db.add(prospect)
        db.commit()
        db.refresh(prospect)

    # Classify inbound replies
    classification = None
    suggested_next_step = None

    agent = get_registry()["stan"]

    if request.direction == "inbound":
        prospect_context = f"{prospect.name}, {prospect.company or ''}, {prospect.title or ''}"
        raw = await agent.classify_reply(request.content, prospect_context=prospect_context)
        classification = ClassificationResult(
            intent=raw.get("intent", "other"),
            confidence=float(raw.get("confidence", 0.5)),
            summary=raw.get("summary", ""),
        )
        suggested_next_step = _NEXT_STEP_MAP.get(classification.intent, "Review manually.")

    # Store interaction
    interaction = Interaction(
        prospect_id=request.prospect_external_id,
        channel=request.channel,
        direction=request.direction,
        content=request.content,
        source=request.source,
        sequence_name=request.sequence_name,
        sequence_step=request.sequence_step,
        reply_intent=classification.intent if classification else None,
        reply_summary=classification.summary if classification else None,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    # Embed — stores context against this prospect for future outreach generation
    direction_label = request.direction.upper()
    text = f"[{direction_label} {request.channel}] {prospect.name} ({prospect.company}): {request.content}"
    embedding_id = await agent.store_memory(
        text,
        metadata={"interaction_id": interaction.id, "intent": classification.intent if classification else None},
        prospect_id=request.prospect_external_id,
    )
    interaction.embedding_id = embedding_id
    db.commit()

    # Post-classification: update score + fire webhook + store successful copy
    if classification is not None:
        # 1. Update prospect score
        updated_score = update_prospect_score(request.prospect_external_id, db)
        db.refresh(prospect)

        # 2. If interested: fire outbound webhook + store successful outbound copy
        if classification.intent == "interested":
            await fire_interested_webhook(prospect, interaction, classification)

            # Find the most recent outbound interaction for this prospect
            last_outbound = (
                db.query(Interaction)
                .filter(
                    Interaction.prospect_id == request.prospect_external_id,
                    Interaction.direction == "outbound",
                )
                .order_by(Interaction.created_at.desc())
                .first()
            )
            if last_outbound:
                prospect_context_key = f"{prospect.name} · {prospect.company or ''} · {prospect.title or ''}"
                # Attempt to extract subject for email interactions
                subject = None
                if last_outbound.channel == "email" and last_outbound.content.startswith("Subject:"):
                    parts = last_outbound.content.split("---", 1)
                    if len(parts) == 2:
                        subject = parts[0].replace("Subject:", "").strip()
                        body_content = parts[1].strip()
                    else:
                        body_content = last_outbound.content
                else:
                    body_content = last_outbound.content

                successful_copy = SuccessfulCopy(
                    channel=last_outbound.channel,
                    objective=last_outbound.sequence_name or "follow_up",
                    prospect_context=prospect_context_key,
                    content=body_content,
                    subject=subject,
                )
                db.add(successful_copy)
                db.commit()

    return WebhookResponse(
        interaction_id=interaction.id,
        classification=classification,
        suggested_next_step=suggested_next_step,
    )


@router.post("/classify/reply", response_model=ClassifyResponse)
async def classify_reply(request: ClassifyRequest):
    """Standalone reply classifier — call without storing an interaction."""
    agent = get_registry()["stan"]
    raw = await agent.classify_reply(request.content, prospect_context=request.context or "")
    return ClassifyResponse(
        classification=ClassificationResult(
            intent=raw.get("intent", "other"),
            confidence=float(raw.get("confidence", 0.5)),
            summary=raw.get("summary", ""),
        ),
        prospect_external_id=request.prospect_external_id,
    )
