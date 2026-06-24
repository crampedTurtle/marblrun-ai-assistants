import os
import uuid
import json
import hashlib
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from openai import AsyncOpenAI
from opensearchpy import OpenSearch, NotFoundError as OSNotFoundError

from ..config import settings

logger = logging.getLogger(__name__)

try:
    import redis.asyncio as aioredis
    _REDIS_AVAILABLE = True
except ImportError:
    _REDIS_AVAILABLE = False


class BaseAgent(ABC):
    def __init__(self, name: str):
        self.name = name
        self.llm = AsyncOpenAI(
            base_url=f"{settings.OLLAMA_BASE_URL}/v1",
            api_key="ollama",
        )
        self.os_client = OpenSearch(
            hosts=[{"host": settings.OPENSEARCH_HOST, "port": settings.OPENSEARCH_PORT}],
            http_auth=(settings.OPENSEARCH_USERNAME, settings.OPENSEARCH_PASSWORD),
            use_ssl=settings.OPENSEARCH_USE_SSL,
            verify_certs=False,
            ssl_show_warn=False,
        )
        self._redis: Any = None
        self._redis_checked = False
        self.index_name = f"marblrun_{name.lower()}"
        self._ensure_index_exists()
        self.system_prompt = self._load_system_prompt()

    # ── Index setup (sync — runs once at startup) ─────────────────────────

    def _index_body(self) -> dict:
        return {
            "settings": {"index": {"knn": True}},
            "mappings": {
                "properties": {
                    "embedding": {
                        "type": "knn_vector",
                        "dimension": settings.VECTOR_SIZE,
                        "method": {
                            "name": "hnsw",
                            "space_type": "innerproduct",
                            "engine": "faiss",
                            "parameters": {"ef_construction": 256, "m": 24},
                        },
                    },
                    "text": {"type": "text"},
                    "agent": {"type": "keyword"},
                    "prospect_id": {"type": "keyword"},
                    "metadata": {"type": "object", "enabled": False},
                }
            },
        }

    def _ensure_index_exists(self):
        try:
            if not self.os_client.indices.exists(index=self.index_name):
                self.os_client.indices.create(index=self.index_name, body=self._index_body())
                logger.info("Created OpenSearch index %s", self.index_name)
        except Exception as e:
            logger.warning("Could not ensure index %s at init: %s", self.index_name, e)

    def _load_system_prompt(self) -> str:
        for path in [
            f"prompts/{self.name.lower()}.txt",
            f"../prompts/{self.name.lower()}.txt",
            f"app/prompts/{self.name.lower()}.txt",
        ]:
            if os.path.exists(path):
                with open(path) as f:
                    return f.read().strip()
        return self._get_default_prompt()

    @abstractmethod
    def _get_default_prompt(self) -> str:
        pass

    # ── Redis cache ────────────────────────────────────────────────────────

    async def _get_redis(self):
        if not _REDIS_AVAILABLE or not settings.VALKEY_URL:
            return None
        if self._redis_checked:
            return self._redis
        try:
            client = aioredis.from_url(settings.VALKEY_URL, decode_responses=True)
            await client.ping()
            self._redis = client
        except Exception:
            self._redis = None
        self._redis_checked = True
        return self._redis

    # ── Core async methods ─────────────────────────────────────────────────

    async def generate_embedding(self, text: str) -> List[float]:
        cache_key = f"emb:{hashlib.sha256(text.encode()).hexdigest()}"

        redis = await self._get_redis()
        if redis:
            cached = await redis.get(cache_key)
            if cached:
                return json.loads(cached)

        response = await self.llm.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=text,
        )
        embedding = response.data[0].embedding

        if redis:
            await redis.setex(cache_key, settings.EMBEDDING_CACHE_TTL, json.dumps(embedding))

        return embedding

    def _lazy_ensure_index(self):
        """Create the index now if it was missing at startup."""
        try:
            if not self.os_client.indices.exists(index=self.index_name):
                self.os_client.indices.create(index=self.index_name, body=self._index_body())
                logger.info("Lazily created OpenSearch index %s", self.index_name)
        except Exception as e:
            logger.warning("lazy_ensure_index %s: %s", self.index_name, e)

    async def store_memory(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        prospect_id: Optional[str] = None,
    ) -> str:
        await asyncio.to_thread(self._lazy_ensure_index)
        embedding = await self.generate_embedding(text)
        doc_id = str(uuid.uuid4())
        await asyncio.to_thread(
            self.os_client.index,
            index=self.index_name,
            id=doc_id,
            body={
                "embedding": embedding,
                "text": text,
                "agent": self.name,
                "prospect_id": prospect_id,
                "metadata": metadata or {},
            },
            refresh=True,
        )
        return doc_id

    async def search_memory(
        self,
        query: str,
        limit: int = 5,
        prospect_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        await asyncio.to_thread(self._lazy_ensure_index)
        query_embedding = await self.generate_embedding(query)
        knn_clause: Dict[str, Any] = {"vector": query_embedding, "k": limit}
        if prospect_id:
            knn_clause["filter"] = {"term": {"prospect_id": prospect_id}}

        try:
            response = await asyncio.to_thread(
                self.os_client.search,
                index=self.index_name,
                body={"size": limit, "query": {"knn": {"embedding": knn_clause}}},
            )
        except OSNotFoundError:
            logger.warning("Index %s still missing during search — returning empty", self.index_name)
            return []

        return [
            {
                "text": hit["_source"]["text"],
                "score": hit["_score"],
                "metadata": hit["_source"].get("metadata", {}),
                "prospect_id": hit["_source"].get("prospect_id"),
            }
            for hit in response["hits"]["hits"]
        ]

    async def generate_response(
        self,
        user_input: str,
        context: Optional[str] = None,
        prospect_id: Optional[str] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        memories = await self.search_memory(user_input, limit=3, prospect_id=prospect_id)
        memory_block = ""
        if memories:
            memory_block = "\n\nRelevant memories:\n" + "\n".join(
                f"- {m['text']}" for m in memories
            )

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": self.system_prompt + memory_block}
        ]

        if context:
            messages.append({"role": "user", "content": f"Context: {context}"})
            messages.append({"role": "assistant", "content": "Understood."})

        if conversation_history:
            messages.extend(conversation_history)
        else:
            messages.append({"role": "user", "content": user_input})

        response = await self.llm.chat.completions.create(
            model=settings.AGENT_MODEL,
            messages=messages,
            max_tokens=1000,
            temperature=0.7,
        )
        return response.choices[0].message.content

    async def classify_reply(
        self, content: str, prospect_context: str = ""
    ) -> Dict[str, Any]:
        context_line = f"\nProspect context: {prospect_context}" if prospect_context else ""
        prompt = (
            f"Classify this inbound reply from a sales prospect.{context_line}\n\n"
            f'Reply: """{content}"""\n\n'
            "Return ONLY a JSON object:\n"
            '{"intent": "interested|objection|unsubscribe|question|out_of_office|other", '
            '"confidence": 0.0, "summary": "one sentence"}'
        )
        response = await self.llm.chat.completions.create(
            model=settings.AGENT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.1,
        )
        raw = response.choices[0].message.content.strip()
        try:
            if "```" in raw:
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            return json.loads(raw.strip())
        except json.JSONDecodeError:
            return {"intent": "other", "confidence": 0.5, "summary": raw[:120]}

    async def store_note(
        self, content: str, metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        return await self.store_memory(content, metadata)
