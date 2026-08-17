from typing import List, Dict, Any
from sqlalchemy import text
from app.db.connection import SessionPrimary
from app.embeddings.local import LocalEmbeddingProvider
from app.embeddings.base import BaseEmbeddingProvider


class VectorRAGService:
    """
    Service for searching unstructured kb_articles using pgvector similarity.
    """

    def __init__(self, embedding_provider: BaseEmbeddingProvider = None):
        self.embedding_provider = embedding_provider or LocalEmbeddingProvider()

    def search_kb(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        query_vector = self.embedding_provider.embed_text(query)
        vector_str = f"[{','.join(str(x) for x in query_vector)}]"

        sql = text("""
            SELECT id, title, body, (embedding <=> :vector) as distance
            FROM kb_articles
            ORDER BY embedding <=> :vector ASC
            LIMIT :top_k;
        """)

        db = SessionPrimary()
        try:
            result = db.execute(sql, {"vector": vector_str, "top_k": top_k})
            articles = []
            for row in result.fetchall():
                articles.append({
                    "id": str(row.id),
                    "title": row.title,
                    "body": row.body,
                    "score": round(1 - float(row.distance), 4)
                })
            return articles
        finally:
            db.close()
