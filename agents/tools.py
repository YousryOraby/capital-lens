"""Deterministic tools exposed to reviewers."""

from pathlib import Path
from typing import Any
from langchain_core.tools import tool
from core.rules import calculate_financial_metrics, define_doi_tier, load_policy_config

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[1] / "data" / "policies.json"
MAX_WEB_SEARCH_CHARACTERS = 1000


def load_corporate_policies(path: Path = DEFAULT_POLICY_PATH) -> dict[str, Any]:
    return load_policy_config(path)


@tool
def get_corporate_policies() -> dict[str, Any]:
    """Load the council's approval and financial guardrails from its policy JSON."""
    return load_corporate_policies()


@tool
def get_doi_tier(amount: float) -> dict[str, Any]:
    """Determine the required approval tier for a funding amount in USD."""
    return define_doi_tier(amount)


@tool
def calculate_project_metrics(
    amount: float,
    projected_annual_benefit: float,
    payback_months: int,
    project_horizon_years: int = 3,
) -> dict[str, Any]:
    """Calculate ROI, discounted NPV, and policy threshold checks."""
    return calculate_financial_metrics(amount, projected_annual_benefit, payback_months, project_horizon_years=project_horizon_years)


@tool
def search_market(query: str, max_results: int = 3) -> list[dict[str, str]]:
    """Search the public web and cap returned text at 1000 characters."""
    try:
        from ddgs import DDGS
        with DDGS() as client:
            results = client.text(query, max_results=max(1, min(max_results, 5)))
            formatted = []
            remaining = MAX_WEB_SEARCH_CHARACTERS
            for item in results:
                title = str(item.get("title", ""))[:min(200, remaining)]
                remaining -= len(title)
                url = str(item.get("href", ""))[:min(300, remaining)]
                remaining -= len(url)
                snippet = str(item.get("body", ""))[:min(500, remaining)]
                remaining -= len(snippet)
                formatted.append({"title": title, "url": url, "snippet": snippet})
                if remaining <= 0:
                    break
            return formatted
    except Exception as exc:
        return [{"title": "Search unavailable", "url": "", "snippet": f"Live search could not run: {exc.__class__.__name__}. Use proposal market notes instead."}]
