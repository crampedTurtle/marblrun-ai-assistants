import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional, Tuple

from ..database import get_db
from ..models import Prospect, SuccessfulCopy
from ..schemas import OutreachRequest, OutreachResponse, BatchOutreachRequest, BatchOutreachResponse
from ..agent_registry import get_registry
from ..config import settings

router = APIRouter()


def _fetch_successful_examples(
    channel: str, objective: str, limit: int, db: Session
) -> List[SuccessfulCopy]:
    return (
        db.query(SuccessfulCopy)
        .filter(SuccessfulCopy.channel == channel, SuccessfulCopy.objective == objective)
        .order_by(SuccessfulCopy.created_at.desc())
        .limit(limit)
        .all()
    )


def _build_outreach_prompt(
    request: OutreachRequest,
    prospect: Prospect,
    memories: list,
    examples: Optional[List[SuccessfulCopy]] = None,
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

    examples_block = ""
    if examples:
        lines = ["Messages that got a positive response (use as inspiration, do not copy):"]
        for ex in examples:
            if ex.subject:
                lines.append(f'  Subject: {ex.subject}')
            lines.append(f'  ---\n  {ex.content}\n')
        examples_block = "\n" + "\n".join(lines) + "\n"

    return (
        f"Write {objective_desc} via {request.channel}.\n\n"
        f"Prospect:\n{profile_block}\n"
        f"{memory_block}{reply_block}{seq_block}"
        f"{examples_block}"
        f"{' '.join(constraints)}\n\n{fmt}"
    )


def _parse_copy_and_subject(raw: str, channel: str) -> Tuple[str, Optional[str]]:
    subject = None
    copy = raw.strip()
    if channel == "email" and raw.startswith("Subject:"):
        parts = raw.split("---", 1)
        if len(parts) == 2:
            subject = parts[0].replace("Subject:", "").strip()
            copy = parts[1].strip()
    return copy, subject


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

    # Learning loop — fetch up to 3 successful examples for same channel + objective
    examples = _fetch_successful_examples(request.channel, request.objective, 3, db)

    prompt = _build_outreach_prompt(request, prospect, memories, examples=examples if examples else None)
    raw = await agent.generate_response(prompt, prospect_id=request.prospect_external_id)

    copy, subject = _parse_copy_and_subject(raw, request.channel)
    quality_score: Optional[int] = None

    # Multi-agent crew
    if settings.CREW_MODE:
        # Step 1: Penny edits for voice/conciseness
        penny = registry.get("penny", agent)
        max_chars = request.max_chars or 600
        penny_prompt = (
            f"Refine this {request.channel} outreach message. Keep it punchy, natural, "
            f"and under {max_chars} chars. Return ONLY the improved copy, no commentary.\n\n{copy}"
        )
        penny_raw = await penny.generate_response(penny_prompt, prospect_id=request.prospect_external_id)
        penny_copy, penny_subject = _parse_copy_and_subject(penny_raw, request.channel)

        # If Penny's edit doesn't include a Subject line on email, keep the original subject
        if request.channel == "email" and penny_subject is None:
            penny_subject = subject

        copy = penny_copy
        subject = penny_subject

        # Step 2: Critic check using the writer agent
        critic_prompt = (
            f"Score this outreach message 1-10 for: personalisation, clarity, compelling hook, "
            f"clear CTA. Reply with JSON only: {{\"score\": N, \"feedback\": \"one sentence\"}}.\n\n{copy}"
        )
        critic_raw = await agent.generate_response(critic_prompt, prospect_id=request.prospect_external_id)
        try:
            # Strip markdown fences if present
            critic_text = critic_raw.strip()
            if critic_text.startswith("```"):
                critic_text = critic_text.split("```")[1]
                if critic_text.startswith("json"):
                    critic_text = critic_text[4:]
            critic_json = json.loads(critic_text)
            quality_score = int(critic_json.get("score", 0))
            feedback = critic_json.get("feedback", "")
        except Exception:
            quality_score = None
            feedback = ""

        # One regeneration if below threshold and feedback exists
        if (
            quality_score is not None
            and quality_score < settings.CREW_QUALITY_THRESHOLD
            and feedback
        ):
            retry_prompt = _build_outreach_prompt(request, prospect, memories, examples=examples if examples else None)
            retry_prompt += f"\n\nPrevious attempt feedback: {feedback}\nIncorporate this feedback in your rewrite."
            retry_raw = await agent.generate_response(retry_prompt, prospect_id=request.prospect_external_id)
            retry_copy, retry_subject = _parse_copy_and_subject(retry_raw, request.channel)

            # Run through Penny again
            penny_retry_prompt = (
                f"Refine this {request.channel} outreach message. Keep it punchy, natural, "
                f"and under {max_chars} chars. Return ONLY the improved copy, no commentary.\n\n{retry_copy}"
            )
            penny_retry_raw = await penny.generate_response(penny_retry_prompt, prospect_id=request.prospect_external_id)
            penny_retry_copy, penny_retry_subject = _parse_copy_and_subject(penny_retry_raw, request.channel)

            copy = penny_retry_copy
            if request.channel == "email":
                subject = penny_retry_subject or retry_subject or subject

    return OutreachResponse(
        copy=copy,
        subject=subject,
        agent_used=agent_name,
        prospect_external_id=request.prospect_external_id,
        quality_score=quality_score,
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
