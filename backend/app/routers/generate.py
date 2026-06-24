import asyncio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..models import Prospect
from ..schemas import OutreachRequest, OutreachResponse, BatchOutreachRequest, BatchOutreachResponse
from ..agent_registry import get_registry
from ..config import settings

router = APIRouter()


def _build_outreach_prompt(request: OutreachRequest, prospect: Prospect, memories: list) -> str:
    profile_lines = [
        f"Name: {prospect.name}",
        f"Company: {prospect.company or 'Unknown'}",
        f"Title: {prospect.title or 'Unknown'}",
    ]
    if prospect.linkedin_url and request.channel == "linkedin":
        profile_lines.append(f"LinkedIn: {prospect.linkedin_url}")
    if prospect.email and request.channel == "email":
        profile_lines.append(f"Email: {prospect.email}")

    profile_block = "\n".join(profile_lines)
    memory_block = ""
    if memories:
        memory_block = "\nPrevious interactions:\n" + "\n".join(f"  - {m['text']}" for m in memories) + "\n"

    reply_block = f'\nYou are replying to:\n"""\n{request.reply_to}\n"""\n' if request.reply_to else ""
    seq_block = ""
    if request.sequence_name and request.sequence_step is not None:
        seq_block = f"\nThis is step {request.sequence_step} of the '{request.sequence_name}' sequence.\n"

    constraints = []
    if request.max_chars:
        constraints.append(f"Keep under {request.max_chars} characters.")
    if request.tone:
        constraints.append(f"Tone: {request.tone}.")

    objective_map = {
        "first_touch": "a first-touch cold outreach message",
        "follow_up": "a follow-up (no reply yet)",
        "reply": "a reply to their message",
        "nurture": "a warm nurture message",
    }
    objective_desc = objective_map.get(request.objective, request.objective)

    if request.channel == "email":
        fmt = (
            "Return EXACTLY this format:\n"
            "Subject: [subject line]\n---\n[email body]\n\nNothing else."
        )
    else:
        fmt = "Return ONLY the LinkedIn message text. Nothing else."

    return (
        f"Write {objective_desc} via {request.channel}.\n\n"
        f"Prospect:\n{profile_block}\n"
        f"{memory_block}{reply_block}{seq_block}"
        f"{' '.join(constraints)}\n\n{fmt}"
    )


async def _generate_single(request: OutreachRequest, db: Session) -> OutreachResponse:
    prospect = db.query(Prospect).filter(Prospect.external_id == request.prospect_external_id).first()
    if not prospect:
        raise HTTPException(
            status_code=404,
            detail=f"Prospect '{request.prospect_external_id}' not found.",
        )

    registry = get_registry()
    agent_name = request.agent if request.agent in registry else "stan"
    agent = registry[agent_name]

    memories = await agent.search_memory(
        f"{prospect.name} {prospect.company} {request.objective}",
        limit=5,
        prospect_id=request.prospect_external_id,
    )

    prompt = _build_outreach_prompt(request, prospect, memories)
    raw = await agent.generate_response(prompt, prospect_id=request.prospect_external_id)

    subject = None
    copy = raw.strip()
    if request.channel == "email" and raw.startswith("Subject:"):
        parts = raw.split("---", 1)
        if len(parts) == 2:
            subject = parts[0].replace("Subject:", "").strip()
            copy = parts[1].strip()

    return OutreachResponse(
        copy=copy,
        subject=subject,
        agent_used=agent_name,
        prospect_external_id=request.prospect_external_id,
    )


@router.post("/generate/outreach", response_model=OutreachResponse)
async def generate_outreach(request: OutreachRequest, db: Session = Depends(get_db)):
    return await _generate_single(request, db)


@router.post("/generate/outreach/batch", response_model=BatchOutreachResponse)
async def generate_outreach_batch(body: BatchOutreachRequest, db: Session = Depends(get_db)):
    """Generate outreach for multiple prospects concurrently (respects BATCH_CONCURRENCY)."""
    semaphore = asyncio.Semaphore(settings.BATCH_CONCURRENCY)

    async def bounded(req: OutreachRequest):
        async with semaphore:
            try:
                return await _generate_single(req, db)
            except Exception:
                return None

    results_raw = await asyncio.gather(*[bounded(r) for r in body.requests])
    results = [r for r in results_raw if r is not None]

    return BatchOutreachResponse(
        results=results,
        succeeded=len(results),
        failed=len(body.requests) - len(results),
    )
