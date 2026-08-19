import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.routers import agents, prospects, generate, webhooks, analytics
from app.middleware.auth import ApiKeyMiddleware
from app.database import engine, Base, get_db
from app.config import settings

Base.metadata.create_all(bind=engine)

# Add new columns to existing tables that create_all won't backfill.
# Using IF NOT EXISTS so this is safe to run on every startup.
with engine.connect() as conn:
    conn.execute(text(
        "ALTER TABLE prospects ADD COLUMN IF NOT EXISTS score INTEGER NOT NULL DEFAULT 50"
    ))
    conn.execute(text(
        "ALTER TABLE prospects ADD COLUMN IF NOT EXISTS score_updated_at TIMESTAMPTZ"
    ))
    conn.commit()

app = FastAPI(
    title="Marblrun AI Platform",
    description=(
        "AI agents with persistent memory. "
        "Integration surface for SSE (LinkedIn) and Signal (email)."
    ),
    version="2.1.0",
)

app.add_middleware(ApiKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router, prefix="/api")
app.include_router(prospects.router, prefix="/api")
app.include_router(generate.router, prefix="/api")
app.include_router(webhooks.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")


@app.get("/")
async def root():
    return {"message": "Marblrun AI Platform", "version": "2.1.0", "docs": "/docs"}


@app.get("/health")
async def health_check():
    checks: dict = {}

    # Postgres
    try:
        db = next(get_db())
        db.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as e:
        checks["postgres"] = f"error: {e}"

    # OpenSearch
    try:
        from app.agent_registry import get_registry
        agent = next(iter(get_registry().values()))
        ok = await asyncio.to_thread(agent.os_client.ping)
        checks["opensearch"] = "ok" if ok else "error: ping failed"
    except Exception as e:
        checks["opensearch"] = f"error: {e}"

    # Ollama
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            checks["ollama"] = "ok" if r.status_code == 200 else f"error: HTTP {r.status_code}"
    except Exception as e:
        checks["ollama"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return JSONResponse(
        content={"status": "healthy" if all_ok else "degraded", "checks": checks},
        status_code=200 if all_ok else 503,
    )


# asyncio needed for health check
import asyncio
