from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Prospect
from ..schemas import OutreachRequest, OutreachResponse
from ..agent_registry import registry

router = APIRouter()


def _build_outreach_prompt(
    request: OutreachRequest,
    prospect: Prospect,
    memories: list,
) -> str:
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
        history = "\n".join(f"  - {m['text']}" for m in memories)
        memory_block = f"\nPrevious interactions with this prospect:\n{history}\n"

    reply_block = ""
    if request.reply_to:
        reply_block = f'\nYou are replying to this message from them:\n"""\n{request.reply_to}\n"""\n'

    constraints = []
    if request.max_chars:
        constraints.append(f"Keep the message under {request.max_chars} characters.")
    if request.tone:
        constraints.append(f"Tone: {request.tone}.")
    constraint_block = (" ".join(constraints)) if constraints else ""

    objective_descriptions = {
        "first_touch": "a first-touch cold outreach message",
        "follow_up": "a follow-up message (they haven't replied yet)",
        "reply": "a reply to their response",
        "nurture": "a nurture message to keep the relationship warm",
    }
    objective_desc = objective_descriptions.get(request.objective, request.objective)

    if request.channel == "email":
        format_instruction = (
            "Return your response in EXACTLY this format:\n"
            "Subject: [subject line]\n"
            "---\n"
            "[email body]\n\n"
            "Nothing else — no commentary."
        )
    else:
        format_instruction = (
            "Return ONLY the LinkedIn message text. No subject, no commentary, nothing else."
        )

    return (
        f"Write {objective_desc} via {request.channel} for this prospect.\n\n"
        f"Prospect profile:\n{profile_block}\n"
        f"{memory_block}"
        f"{reply_block}"
        f"{constraint_block}\n\n"
        f"{format_instruction}"
    )


@router.post("/generate/outreach", response_model=OutreachResponse)
async def generate_outreach(
    request: OutreachRequest,
    db: Session = Depends(get_db),
):
    """
    Generate personalized outreach copy for a prospect.
    Intended to be called by SSE (LinkedIn) and Signal (email).
    """
    prospect = (
        db.query(Prospect)
        .filter(Prospect.external_id == request.prospect_external_id)
        .first()
    )
    if not prospect:
        raise HTTPException(
            status_code=404,
            detail=f"Prospect '{request.prospect_external_id}' not found. "
            "Create them via POST /api/prospects first.",
        )

    agent_name = request.agent if request.agent in registry else "stan"
    agent = registry[agent_name]

    memories = agent.search_memory(
        f"{prospect.name} {prospect.company} {request.objective}",
        limit=5,
        prospect_id=request.prospect_external_id,
    )

    prompt = _build_outreach_prompt(request, prospect, memories)
    raw = agent.generate_response(prompt, prospect_id=request.prospect_external_id)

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
