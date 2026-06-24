import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models import Prospect, Interaction
from ..schemas import (
    ProspectRequest,
    ProspectResponse,
    InteractionRequest,
    InteractionResponse,
)
from ..agent_registry import registry

router = APIRouter()


@router.post("/prospects", response_model=ProspectResponse)
async def upsert_prospect(request: ProspectRequest, db: Session = Depends(get_db)):
    """Create or update a prospect. external_id is the stable key from SSE/Signal."""
    prospect = (
        db.query(Prospect).filter(Prospect.external_id == request.external_id).first()
    )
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
    return ProspectResponse(
        id=prospect.id,
        external_id=prospect.external_id,
        source=prospect.source,
        name=prospect.name,
        company=prospect.company,
        title=prospect.title,
        email=prospect.email,
        linkedin_url=prospect.linkedin_url,
        created_at=prospect.created_at,
    )


@router.get("/prospects/{external_id}", response_model=ProspectResponse)
async def get_prospect(external_id: str, db: Session = Depends(get_db)):
    prospect = (
        db.query(Prospect).filter(Prospect.external_id == external_id).first()
    )
    if not prospect:
        raise HTTPException(status_code=404, detail="Prospect not found")
    return ProspectResponse(
        id=prospect.id,
        external_id=prospect.external_id,
        source=prospect.source,
        name=prospect.name,
        company=prospect.company,
        title=prospect.title,
        email=prospect.email,
        linkedin_url=prospect.linkedin_url,
        created_at=prospect.created_at,
    )


@router.post(
    "/prospects/{external_id}/interaction", response_model=InteractionResponse
)
async def record_interaction(
    external_id: str,
    request: InteractionRequest,
    db: Session = Depends(get_db),
):
    """Record a sent or received message and embed it against this prospect."""
    prospect = (
        db.query(Prospect).filter(Prospect.external_id == external_id).first()
    )
    if not prospect:
        raise HTTPException(status_code=404, detail="Prospect not found")

    interaction = Interaction(
        prospect_id=external_id,
        channel=request.channel,
        direction=request.direction,
        content=request.content,
        source=request.source,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    # Embed against Stan (the SDR agent) so outreach generation can recall it
    agent = registry["stan"]
    text = (
        f"[{request.direction.upper()} {request.channel}] "
        f"{prospect.name} ({prospect.company}): {request.content}"
    )
    embedding_id = agent.store_memory(
        text,
        metadata={"interaction_id": interaction.id, "channel": request.channel},
        prospect_id=external_id,
    )
    interaction.embedding_id = embedding_id
    db.commit()

    return InteractionResponse(
        id=interaction.id,
        prospect_id=interaction.prospect_id,
        channel=interaction.channel,
        direction=interaction.direction,
        content=interaction.content,
        source=interaction.source,
        created_at=interaction.created_at,
    )


@router.get(
    "/prospects/{external_id}/interactions", response_model=List[InteractionResponse]
)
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
    return [
        InteractionResponse(
            id=i.id,
            prospect_id=i.prospect_id,
            channel=i.channel,
            direction=i.direction,
            content=i.content,
            source=i.source,
            created_at=i.created_at,
        )
        for i in interactions
    ]
