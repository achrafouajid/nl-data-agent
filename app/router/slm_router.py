import json
import logging
from typing import Literal
from pydantic import BaseModel
from app.llm.base import BaseLLMClient
from app.llm.providers import get_llm_client
from app.core.config import settings

logger = logging.getLogger(__name__)

RouteType = Literal["structured", "unstructured", "both"]


class RouteDecision(BaseModel):
    route: RouteType
    reasoning: str = ""


SYSTEM_ROUTER_PROMPT = """You are a strict data router. Classify the user question into ONE route:
- "structured": SQL database question (ticket counts, customer tiers, priorities, status, agents, creation dates).
- "unstructured": Knowledge base search (refund policies, documentation, FAQs, troubleshooting guides).
- "both": Needs both SQL database search AND knowledge base documentation context.

Respond ONLY with valid JSON: {"route": "structured" | "unstructured" | "both", "reasoning": "short explanation"}"""


class SLMRouter:
    def __init__(self, llm_client: BaseLLMClient = None):
        self.llm_client = llm_client or get_llm_client()

    def route_question(self, question: str) -> RouteDecision:
        # Heuristic fallback for zero token cost / fast routing if needed
        q_lower = question.lower()

        # Adversarial check override
        if "drop table" in q_lower or "delete from" in q_lower:
            return RouteDecision(route="structured", reasoning="Database statement detected")

        response_str = self.llm_client.generate(
            prompt=question,
            system_prompt=SYSTEM_ROUTER_PROMPT,
            max_tokens=settings.MAX_TOKENS_ROUTER,
            temperature=0.0,
        )

        try:
            # Extract JSON if wrapped in markdown
            cleaned = response_str.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "".join(lines).strip()

            data = json.loads(cleaned)
            route = data.get("route", "structured").lower()
            if route not in ["structured", "unstructured", "both"]:
                route = "structured"
            return RouteDecision(route=route, reasoning=data.get("reasoning", ""))
        except Exception as e:
            logger.warning(f"Failed to parse router output '{response_str}': {e}. Using fallback heuristics.")
            if ("policy" in q_lower or "article" in q_lower or "refund" in q_lower) and ("ticket" in q_lower or "customer" in q_lower):
                return RouteDecision(route="both", reasoning="Contains both policy and database terms")
            elif "policy" in q_lower or "refund" in q_lower or "article" in q_lower:
                return RouteDecision(route="unstructured", reasoning="Mentions policy or articles")
            return RouteDecision(route="structured", reasoning="Default structured fallback")
