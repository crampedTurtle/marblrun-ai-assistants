from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import json

from ..database import get_db
from ..models import Conversation, Note
from ..schemas import ChatRequest, ChatResponse, NoteRequest, NoteResponse, SearchResponse, SearchResult
from ..agent_registry import registry

router = APIRouter()


@router.post("/agent/{agent_name}/chat", response_model=ChatResponse)
async def chat_with_agent(
    agent_name: str,
    request: ChatRequest,
    db: Session = Depends(get_db),
):
    if agent_name not in registry:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")

    agent = registry[agent_name]
    response = agent.generate_response(
        request.message,
        context=request.context,
        prospect_id=request.prospect_id,
    )

    conversation = Conversation(
        agent_name=agent_name,
        user_input=request.message,
        agent_response=response,
        prospect_id=request.prospect_id,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    embedding_id = agent.store_memory(
        f"User: {request.message}\nAgent: {response}",
        metadata={"conversation_id": conversation.id},
        prospect_id=request.prospect_id,
    )
    conversation.embedding_id = embedding_id
    db.commit()

    return ChatResponse(
        response=response,
        agent_name=agent_name,
        conversation_id=conversation.id,
    )


@router.post("/agent/{agent_name}/note", response_model=NoteResponse)
async def store_note(
    agent_name: str,
    request: NoteRequest,
    db: Session = Depends(get_db),
):
    if agent_name not in registry:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")

    agent = registry[agent_name]

    note = Note(
        agent_name=agent_name,
        content=request.content,
        extra=json.dumps(request.metadata) if request.metadata else None,
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    embedding_id = agent.store_memory(
        request.content,
        metadata={"note_id": note.id, **(request.metadata or {})},
    )
    note.embedding_id = embedding_id
    db.commit()

    return NoteResponse(
        id=note.id,
        content=note.content,
        agent_name=note.agent_name,
        created_at=note.created_at,
    )


@router.get("/agent/{agent_name}/search", response_model=SearchResponse)
async def search_agent_memory(
    agent_name: str,
    q: str,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    if agent_name not in registry:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")

    agent = registry[agent_name]
    memory_results = agent.search_memory(q, limit)

    results = []
    for memory in memory_results:
        meta = memory.get("metadata", {})
        conversation = (
            db.query(Conversation)
            .filter(Conversation.embedding_id == meta.get("conversation_id"))
            .first()
            if meta.get("conversation_id")
            else None
        )
        note = (
            db.query(Note)
            .filter(Note.embedding_id == meta.get("note_id"))
            .first()
            if meta.get("note_id")
            else None
        )

        source = "conversation" if conversation else ("note" if note else "memory")
        created_at = (
            conversation.created_at if conversation else (note.created_at if note else None)
        )
        results.append(
            SearchResult(
                content=memory["text"],
                score=memory["score"],
                source=source,
                created_at=created_at,
            )
        )

    return SearchResponse(results=results, query=q, agent_name=agent_name)


@router.get("/agents")
async def list_agents():
    return {
        "agents": [
            {
                "name": name,
                "display_name": agent.name,
                "description": agent._get_default_prompt()[:200] + "...",
            }
            for name, agent in registry.items()
        ]
    }
