from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import agents, prospects, generate
from app.database import engine, Base
from app.config import settings

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Marblrun AI Assistant Platform",
    description="AI agents with persistent memory. Integration surface for SSE (LinkedIn) and Signal (email).",
    version="2.0.0",
)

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


@app.get("/")
async def root():
    return {"message": "Marblrun AI Platform", "version": "2.0.0", "docs": "/docs"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
