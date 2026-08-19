from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import Dict, Any

from ..database import get_db
from ..models import Prospect, Interaction

router = APIRouter()


@router.get("/analytics/summary")
async def analytics_summary(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """High-level platform stats for the dashboard."""

    total_prospects = db.query(func.count(Prospect.id)).scalar() or 0
    by_source = {
        row[0]: row[1]
        for row in db.query(Prospect.source, func.count(Prospect.id))
        .group_by(Prospect.source).all()
    }
    interested = (
        db.query(func.count(func.distinct(Interaction.prospect_id)))
        .filter(Interaction.reply_intent == "interested")
        .scalar() or 0
    )

    outbound = (
        db.query(func.count(Interaction.id))
        .filter(Interaction.direction == "outbound").scalar() or 0
    )
    inbound = (
        db.query(func.count(Interaction.id))
        .filter(Interaction.direction == "inbound").scalar() or 0
    )
    by_channel = {
        row[0]: row[1]
        for row in db.query(Interaction.channel, func.count(Interaction.id))
        .group_by(Interaction.channel).all()
    }
    intent_counts = {
        row[0]: row[1]
        for row in db.query(Interaction.reply_intent, func.count(Interaction.id))
        .filter(Interaction.reply_intent.isnot(None))
        .group_by(Interaction.reply_intent).all()
    }

    seq_totals = {
        row[0]: row[1]
        for row in db.query(Interaction.sequence_name, func.count(Interaction.id))
        .filter(Interaction.sequence_name.isnot(None))
        .group_by(Interaction.sequence_name).all()
    }
    seq_replies = {
        row[0]: row[1]
        for row in db.query(Interaction.sequence_name, func.count(Interaction.id))
        .filter(
            Interaction.sequence_name.isnot(None),
            Interaction.direction == "inbound",
        )
        .group_by(Interaction.sequence_name).all()
    }
    sequences = {
        name: {
            "total_interactions": total,
            "replies": seq_replies.get(name, 0),
            "reply_rate": round(seq_replies.get(name, 0) / total, 3) if total else 0.0,
        }
        for name, total in seq_totals.items()
    }

    return {
        "prospects": {"total": total_prospects, "by_source": by_source, "interested": interested},
        "interactions": {
            "total": outbound + inbound,
            "outbound": outbound,
            "inbound": inbound,
            "by_channel": by_channel,
            "response_rate": round(inbound / outbound, 3) if outbound else 0.0,
        },
        "reply_intents": intent_counts,
        "sequences": sequences,
    }
