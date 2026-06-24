import os
import uuid
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

from openai import OpenAI
from opensearchpy import OpenSearch

from ..config import settings


class BaseAgent(ABC):
    def __init__(self, name: str):
        self.name = name
        # Ollama exposes an OpenAI-compatible API at /v1
        self.llm = OpenAI(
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
        self.index_name = f"marblrun_{name.lower()}"
        self._ensure_index_exists()
        self.system_prompt = self._load_system_prompt()

    def _ensure_index_exists(self):
        if self.os_client.indices.exists(index=self.index_name):
            return
        self.os_client.indices.create(
            index=self.index_name,
            body={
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
                                "parameters": {"ef_construction": 128, "m": 16},
                            },
                        },
                        "text": {"type": "text"},
                        "agent": {"type": "keyword"},
                        "prospect_id": {"type": "keyword"},
                        "metadata": {"type": "object", "enabled": False},
                    }
                },
            },
        )

    def _load_system_prompt(self) -> str:
        possible_paths = [
            f"prompts/{self.name.lower()}.txt",
            f"../prompts/{self.name.lower()}.txt",
            f"app/prompts/{self.name.lower()}.txt",
        ]
        for path in possible_paths:
            if os.path.exists(path):
                with open(path, "r") as f:
                    return f.read().strip()
        return self._get_default_prompt()

    @abstractmethod
    def _get_default_prompt(self) -> str:
        pass

    def generate_embedding(self, text: str) -> List[float]:
        response = self.llm.embeddings.create(
            model=settings.EMBEDDING_MODEL,
            input=text,
        )
        return response.data[0].embedding

    def store_memory(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        prospect_id: Optional[str] = None,
    ) -> str:
        embedding = self.generate_embedding(text)
        doc_id = str(uuid.uuid4())
        self.os_client.index(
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

    def search_memory(
        self,
        query: str,
        limit: int = 5,
        prospect_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query_embedding = self.generate_embedding(query)
        knn_clause = {"vector": query_embedding, "k": limit}

        if prospect_id:
            # Native knn filter (OpenSearch 2.x+)
            knn_clause["filter"] = {"term": {"prospect_id": prospect_id}}

        response = self.os_client.search(
            index=self.index_name,
            body={
                "size": limit,
                "query": {"knn": {"embedding": knn_clause}},
            },
        )

        return [
            {
                "text": hit["_source"]["text"],
                "score": hit["_score"],
                "metadata": hit["_source"].get("metadata", {}),
                "prospect_id": hit["_source"].get("prospect_id"),
            }
            for hit in response["hits"]["hits"]
        ]

    def generate_response(
        self,
        user_input: str,
        context: Optional[str] = None,
        prospect_id: Optional[str] = None,
    ) -> str:
        memories = self.search_memory(user_input, limit=3, prospect_id=prospect_id)
        memory_block = ""
        if memories:
            memory_block = "\n\nRelevant memories:\n" + "\n".join(
                f"- {m['text']}" for m in memories
            )

        system_content = self.system_prompt + memory_block
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_content}]

        if context:
            messages.append({"role": "user", "content": f"Context: {context}"})
            messages.append(
                {"role": "assistant", "content": "Understood, I have that context."}
            )

        messages.append({"role": "user", "content": user_input})

        response = self.llm.chat.completions.create(
            model=settings.AGENT_MODEL,
            messages=messages,
            max_tokens=1000,
            temperature=0.7,
        )
        return response.choices[0].message.content

    def store_note(
        self, content: str, metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        return self.store_memory(content, metadata)
