from sqlalchemy.orm import Session
from sqlalchemy.sql import func as sqlfunc
from ..models import Prospect, Interaction

_INTENT_DELTA = {
    "interested":    35,
    "question":      15,
    "out_of_office":  0,
    "other":          5,
    "objection":    -15,
    "unsubscribe": -999,  # hard-stop → 0
}


def compute_score(prospect_id: str, db: Session) -> int:
    interactions = db.query(Interaction).filter(Interaction.prospect_id == prospect_id).all()
    score = 50
    outbound_count = 0
    has_inbound = False
    for ix in interactions:
        if ix.direction == "outbound":
            outbound_count += 1
        elif ix.direction == "inbound":
            has_inbound = True
            delta = _INTENT_DELTA.get(ix.reply_intent or "other", 0)
            if delta == -999:
                return 0
            score += delta
    if outbound_count > 3 and not has_inbound:
        score -= (outbound_count - 3) * 3
    if has_inbound:
        score += 10
    return max(0, min(100, score))


def update_prospect_score(prospect_id: str, db: Session) -> int:
    score = compute_score(prospect_id, db)
    db.query(Prospect).filter(Prospect.external_id == prospect_id).update(
        {"score": score, "score_updated_at": sqlfunc.now()}
    )
    db.commit()
    return score
