import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional

from ..database import get_db
from ..models import Prospect, Interaction
from ..schemas import (
    ProspectRequest, ProspectResponse,
    InteractionRequest, InteractionResponse,
)
from ..agent_registry import get_registry

router = APIRouter()


@router.get("/prospects", response_model=List[ProspectResponse])
async def list_prospects(
    source: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(Prospect)
    if source:
        query = query.filter(Prospect.source == source)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            Prospect.name.ilike(pattern)
            | Prospect.company.ilike(pattern)
            | Prospect.email.ilike(pattern)
        )
    prospects = query.order_by(Prospect.created_at.desc()).offset(offset).limit(limit).all()
    return [_prospect_response(p) for p in prospects]


@router.post("/prospects", response_model=ProspectResponse)
async def upsert_prospect(request: ProspectRequest, db: Session = Depends(get_db)):
    prospect = db.query(Prospect).filter(Prospect.external_id == request.external_id).first()
    if prospect:
        prospect.name = request.name
        prospect.company = request.company
        prospect.title = request.title
        prospect.email = request.email
        prospect.linkedin_url = request.linkedin_url
        prospect.source = request.source
        prospect.extra = json.dumps(request.extra) if request.extra else None
    else:
        prospect = Prospect(
            external_id=request.external_id,
            source=request.source,
            name=request.name,
            company=request.company,
            title=request.title,
            email=request.email,
            linkedin_url=request.linkedin_url,
            extra=json.dumps(request.extra) if request.extra else None,
        )
        db.add(prospect)
    db.commit()
    db.refresh(prospect)
    return _prospect_response(prospect)


@router.get("/prospects/{external_id}", response_model=ProspectResponse)
async def get_prospect(external_id: str, db: Session = Depends(get_db)):
    prospect = db.query(Prospect).filter(Prospect.external_id == external_id).first()
    if not prospect:
        raise HTTPException(status_code=404, detail="Prospect not found")
    return _prospect_response(prospect)


@router.get("/prospects/{external_id}/next-action")
async def next_action(external_id: str, db: Session = Depends(get_db)):
    prospect = db.query(Prospect).filter(Prospect.external_id == external_id).first()
    if not prospect:
        raise HTTPException(404, "Prospect not found")

    interactions = (
        db.query(Interaction)
        .filter(Interaction.prospect_id == external_id)
        .order_by(Interaction.created_at.desc())
        .limit(20)
        .all()
    )
    outbound_count = sum(1 for ix in interactions if ix.direction == "outbound")
    last_inbound = next((ix for ix in interactions if ix.direction == "inbound"), None)

    score = prospect.score or 50

    if last_inbound:
        intent = last_inbound.reply_intent
        action_map = {
            "interested":    ("book_call",        "🔥 Prospect is interested — book a call now."),
            "question":      ("reply",            "💬 Answer their question, then re-engage."),
            "objection":     ("objection_handle", "🤔 Send an objection-handling reply."),
            "unsubscribe":   ("stop",             "🚫 Remove from all sequences immediately."),
            "out_of_office": ("wait",             "⏳ Re-queue in 5 business days."),
        }
        action, message = action_map.get(intent, ("follow_up", "📬 Reply to their message."))
        return {"action": action, "message": message, "score": score, "last_intent": intent}

    if outbound_count == 0:
        return {"action": "first_touch", "message": "👋 No outreach yet — send a first-touch message.", "score": score}
    elif outbound_count < 4:
        return {"action": "follow_up", "message": f"📬 Sent {outbound_count} message(s), no reply — follow up.", "score": score}
    else:
        return {"action": "cool_off", "message": f"❄️  {outbound_count} touches, no reply — consider pausing.", "score": score}


@router.post("/prospects/{external_id}/interaction", response_model=InteractionResponse)
async def record_interaction(
    external_id: str,
    request: InteractionRequest,
    db: Session = Depends(get_db),
):
    prospect = db.query(Prospect).filter(Prospect.external_id == external_id).first()
    if not prospect:
        raise HTTPException(status_code=404, detail="Prospect not found")

    interaction = Interaction(
        prospect_id=external_id,
        channel=request.channel,
        direction=request.direction,
        content=request.content,
        source=request.source,
        sequence_name=request.sequence_name,
        sequence_step=request.sequence_step,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    agent = get_registry()["stan"]
    text = (
        f"[{request.direction.upper()} {request.channel}] "
        f"{prospect.name} ({prospect.company}): {request.content}"
    )
    embedding_id = await agent.store_memory(
        text,
        metadata={"interaction_id": interaction.id, "channel": request.channel},
        prospect_id=external_id,
    )
    interaction.embedding_id = embedding_id
    db.commit()

    return _interaction_response(interaction)


@router.get("/prospects/{external_id}/interactions", response_model=List[InteractionResponse])
async def list_interactions(
    external_id: str,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    interactions = (
        db.query(Interaction)
        .filter(Interaction.prospect_id == external_id)
        .order_by(Interaction.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_interaction_response(i) for i in interactions]


# ── Helpers ────────────────────────────────────────────────────────────────────

def _prospect_response(p: Prospect) -> ProspectResponse:
    return ProspectResponse(
        id=p.id, external_id=p.external_id, source=p.source,
        name=p.name, company=p.company, title=p.title,
        email=p.email, linkedin_url=p.linkedin_url, created_at=p.created_at,
        score=p.score if p.score is not None else 50,
    )


def _interaction_response(i: Interaction) -> InteractionResponse:
    return InteractionResponse(
        id=i.id, prospect_id=i.prospect_id, channel=i.channel,
        direction=i.direction, content=i.content, source=i.source,
        sequence_name=i.sequence_name, sequence_step=i.sequence_step,
        reply_intent=i.reply_intent, reply_summary=i.reply_summary,
        created_at=i.created_at,
    )
