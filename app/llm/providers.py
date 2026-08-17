import json
import logging
import httpx
from typing import Optional
from app.llm.base import BaseLLMClient
from app.core.config import settings

logger = logging.getLogger(__name__)


class MockLLMClient(BaseLLMClient):
    """Zero-cost deterministic Mock LLM provider for tests and local development."""

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 300,
        temperature: float = 0.0,
    ) -> str:
        prompt_lower = prompt.lower()
        sys_lower = (system_prompt or "").lower()

        # 1. Routing classification
        if "router" in sys_lower or "classify" in sys_lower:
            has_unstructured = any(k in prompt_lower for k in ("policy", "refund", "article", "faq", "guide"))
            has_structured = any(k in prompt_lower for k in ("ticket", "customer", "count", "priority", "enterprise", "status"))
            if has_unstructured and has_structured:
                return '{"route": "both", "reasoning": "Contains both structured and unstructured signals"}'
            if has_unstructured:
                return '{"route": "unstructured", "reasoning": "Knowledge base question"}'
            return '{"route": "structured", "reasoning": "Database question"}'

        # 2. Text-to-SQL generation
        if "dba" in sys_lower or "sql" in sys_lower or "select" in sys_lower:
            user_part = prompt_lower.split("user question:")[-1] if "user question:" in prompt_lower else prompt_lower
            if "drop" in user_part:
                return "DROP TABLE tickets;"
            if "high-priority" in user_part or ("enterprise" in user_part and "ticket" in user_part):
                return (
                    "SELECT COUNT(*) AS high_priority_unresolved_count "
                    "FROM tickets t JOIN customers c ON t.customer_id = c.id "
                    "WHERE t.priority = 'high' AND t.status != 'resolved' AND c.plan_tier = 'enterprise' LIMIT 50;"
                )
            return "SELECT COUNT(*) AS total_tickets FROM tickets LIMIT 50;"

        # 3. Answer synthesis — anything else is a synthesis call
        return (
            "Based on the database records and documentation: "
            "There are matching tickets for enterprise customers. "
            "The system refund policy permits full refunds within 30 days of purchase."
        )


class GroqLLMClient(BaseLLMClient):
    """Groq API provider (Llama 3.1 8B Instant). Fast & cost-effective."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.GROQ_API_KEY
        self.model = model or settings.SLM_MODEL
        self.url = "https://api.groq.com/openai/v1/chat/completions"

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 300,
        temperature: float = 0.0,
    ) -> str:
        if not self.api_key:
            logger.warning("Groq API Key missing, falling back to Mock provider.")
            return MockLLMClient().generate(prompt, system_prompt, max_tokens, temperature)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(self.url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.error(f"Groq API call failed: {e}. Falling back to MockLLMClient.")
            return MockLLMClient().generate(prompt, system_prompt, max_tokens, temperature)


class DeepSeekLLMClient(BaseLLMClient):
    """DeepSeek API provider for complex SQL drafting / answer synthesis."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.DEEPSEEK_API_KEY
        self.model = model or settings.MEDIUM_MODEL
        self.url = "https://api.deepseek.com/chat/completions"

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 500,
        temperature: float = 0.0,
    ) -> str:
        if not self.api_key:
            logger.warning("DeepSeek API Key missing, falling back to Groq or Mock provider.")
            return GroqLLMClient().generate(prompt, system_prompt, max_tokens, temperature)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(self.url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.error(f"DeepSeek API call failed: {e}. Falling back to GroqLLMClient.")
            return GroqLLMClient().generate(prompt, system_prompt, max_tokens, temperature)


def get_llm_client(provider_override: Optional[str] = None) -> BaseLLMClient:
    provider = provider_override or settings.LLM_PROVIDER
    provider = provider.lower()

    if provider == "groq":
        return GroqLLMClient()
    elif provider == "deepseek":
        return DeepSeekLLMClient()
    elif provider == "mock":
        return MockLLMClient()
    else:
        return MockLLMClient()
