import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:password@192.168.4.39:5432/ai_assistants"
    )

    # Ollama (local LLM — OpenAI-compatible API)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://vm-ai2.home.lan:11434")
    AGENT_MODEL: str = os.getenv("AGENT_MODEL", "qwen2.5")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "mxbai-embed-large")
    VECTOR_SIZE: int = int(os.getenv("VECTOR_SIZE", "1024"))  # mxbai-embed-large dims

    # OpenSearch
    OPENSEARCH_HOST: str = os.getenv("OPENSEARCH_HOST", "vm-ai.home.lan")
    OPENSEARCH_PORT: int = int(os.getenv("OPENSEARCH_PORT", "9200"))
    OPENSEARCH_USERNAME: str = os.getenv("OPENSEARCH_USERNAME", "admin")
    OPENSEARCH_PASSWORD: str = os.getenv("OPENSEARCH_PASSWORD", "admin")
    OPENSEARCH_USE_SSL: bool = os.getenv("OPENSEARCH_USE_SSL", "false").lower() == "true"

    # CORS — comma-separated list of allowed origins
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://frontend:3000"
    )

    SIMILARITY_K: int = int(os.getenv("SIMILARITY_K", "5"))


settings = Settings()
