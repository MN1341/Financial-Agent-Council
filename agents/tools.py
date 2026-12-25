"""Policy lookup, financial calculations, and optional web search."""

import json
from pathlib import Path

from langchain_core.tools import tool

from core.policies import load_policies, search_policies
from core.rules import compute_financial_metrics, get_doa_tier
from infra.config import get_settings

MAX_WEB_SEARCH_CHARS = 3000


def search_policies_text(topic: str, policies_path: Path | None = None, *, simulated: bool = False) -> str:
    records = load_policies(policies_path or get_settings().policies_path, allow_simulated=simulated)
    matches = search_policies(topic, records)[:3]
    if not matches:
        return "Unverified: no matching approved policy was found."
    return "\n".join(
        f"[{p['id']}] {p['topic']} — {p['rule']} (Source: {p['source']})"
        for p in matches
    )


@tool
def check_policy(topic: str) -> str:
    """Find approved policy records matching a topic."""
    return search_policies_text(topic)


def make_demo_policy_tool(path: Path):
    @tool("check_policy")
    def demo_check_policy(topic: str) -> str:
        """Find fictional policy records for the simulation."""
        return search_policies_text(topic, path, simulated=True)

    return demo_check_policy


@tool
def calculate_financials(
    amount: float, expected_annual_benefits: float, project_year: int,
    discount_rate: float = 0.10,
) -> str:
    """Calculate financial metrics and the provisional approval tier."""
    metrics = compute_financial_metrics(amount, expected_annual_benefits, project_year, discount_rate)
    return json.dumps({"doa_tier": get_doa_tier(amount), **metrics}, indent=2)


@tool
def web_search(query: str) -> str:
    """Search for external information. Results are unverified snippets."""
    try:
        from ddgs import DDGS
        with DDGS() as search:
            results = list(search.text(query, max_results=3))
        if not results:
            return "No search results found."
        text = "\n".join(
            f"{r.get('title', '')}: {r.get('body', '')} (URL: {r.get('href', '')})"
            for r in results
        )
        return text[:MAX_WEB_SEARCH_CHARS]
    except Exception as exc:
        return f"Web search unavailable ({type(exc).__name__})."
