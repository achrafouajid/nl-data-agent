from typing import List
from sentence_transformers import SentenceTransformer
from app.embeddings.base import BaseEmbeddingProvider
from app.core.config import settings


class LocalEmbeddingProvider(BaseEmbeddingProvider):
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LocalEmbeddingProvider, cls).__new__(cls)
            cls._model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
        return cls._instance

    def embed_text(self, text: str) -> List[float]:
        embedding = self._model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        embeddings = self._model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()
