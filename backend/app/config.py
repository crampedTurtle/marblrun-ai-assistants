import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:password@192.168.4.39:5432/ai_assistants"
    )

    # Ollama (OpenAI-compatible)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://vm-ai2.home.lan:11434")
    AGENT_MODEL: str = os.getenv("AGENT_MODEL", "qwen2.5:7b-instruct")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "mxbai-embed-large")
    VECTOR_SIZE: int = int(os.getenv("VECTOR_SIZE", "1024"))

    # OpenSearch
    OPENSEARCH_HOST: str = os.getenv("OPENSEARCH_HOST", "vm-ai.home.lan")
    OPENSEARCH_PORT: int = int(os.getenv("OPENSEARCH_PORT", "9200"))
    OPENSEARCH_USERNAME: str = os.getenv("OPENSEARCH_USERNAME", "admin")
    OPENSEARCH_PASSWORD: str = os.getenv("OPENSEARCH_PASSWORD", "admin")
    OPENSEARCH_USE_SSL: bool = os.getenv("OPENSEARCH_USE_SSL", "false").lower() == "true"

    # Valkey/Redis — optional. Leave empty to disable embedding cache.
    VALKEY_URL: str = os.getenv("VALKEY_URL", "")
    EMBEDDING_CACHE_TTL: int = int(os.getenv("EMBEDDING_CACHE_TTL", "86400"))  # 24h

    # Batch generation concurrency limit
    BATCH_CONCURRENCY: int = int(os.getenv("BATCH_CONCURRENCY", "3"))

    # CORS
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://frontend:3000"
    )

    SIMILARITY_K: int = int(os.getenv("SIMILARITY_K", "5"))

    # API key auth — set API_KEY env var to enable. Leave empty to disable (dev only).
    API_KEY: str = os.getenv("API_KEY", "")

    # Outbound webhook — fired when a prospect replies with intent "interested"
    OUTBOUND_WEBHOOK_URL: str = os.getenv("OUTBOUND_WEBHOOK_URL", "")
    OUTBOUND_WEBHOOK_SECRET: str = os.getenv("OUTBOUND_WEBHOOK_SECRET", "")

    # Multi-agent crew mode
    CREW_MODE: bool = os.getenv("CREW_MODE", "true").lower() == "true"
    CREW_QUALITY_THRESHOLD: int = int(os.getenv("CREW_QUALITY_THRESHOLD", "6"))


settings = Settings()
