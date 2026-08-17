import pytest
from app.router.slm_router import SLMRouter
from app.llm.providers import MockLLMClient
from app.embeddings.local import LocalEmbeddingProvider


def test_mock_llm_router():
    router = SLMRouter(llm_client=MockLLMClient())

    decision_structured = router.route_question("How many tickets are open?")
    assert decision_structured.route == "structured"

    decision_unstructured = router.route_question("What is our refund policy?")
    assert decision_unstructured.route == "unstructured"

    decision_both = router.route_question("What is the refund policy for enterprise customers with open tickets?")
    assert decision_both.route == "both"


def test_local_embedding_provider():
    provider = LocalEmbeddingProvider()
    vec = provider.embed_text("Test embedding text")
    assert isinstance(vec, list)
    assert len(vec) == 384
