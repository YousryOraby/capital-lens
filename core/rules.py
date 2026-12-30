"""Deterministic corporate guardrails used by every review."""

import json
from pathlib import Path
from typing import Any

POLICY_PATH = Path(__file__).resolve().parents[1] / "data" / "policies.json"


def load_policy_config(path: Path = POLICY_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as policy_file:
        return json.load(policy_file)


_POLICIES = load_policy_config()
_DOA_TIERS = _POLICIES["delegation_of_authority"]
DOI_CONTROL_THRESHOLD = float(_DOA_TIERS[0]["max_amount"])
DOI_CFO_THRESHOLD = float(_DOA_TIERS[1]["max_amount"])
DEFAULT_DISCOUNT_RATE = float(_POLICIES["default_discount_rate"])
MAX_PAYBACK_MONTHS = int(_POLICIES["max_payback_months"])
MINIMUM_ROI_PERCENT = float(_POLICIES["minimum_roi_percent"])


def define_doi_tier(amount: float) -> dict[str, Any]:
    """Return a stable approval tier based on the requested amount."""
    for item in _DOA_TIERS:
        max_amount = item["max_amount"]
        if max_amount is None or amount <= float(max_amount):
            return {"amount": round(amount, 2), "tier": item["tier"], "required_approver": item["required_approver"]}
    raise ValueError("No delegation tier covers this amount.")


def calculate_financial_metrics(
    amount: float,
    projected_annual_benefit: float,
    payback_months: int,
    discount_rate: float | None = None,
    project_horizon_years: int = 3,
) -> dict[str, float | int | bool]:
    """Calculate simple ROI, payback, and discounted NPV using fixed equations."""
    discount_rate = DEFAULT_DISCOUNT_RATE if discount_rate is None else discount_rate
    roi_percent = ((projected_annual_benefit * project_horizon_years - amount) / amount) * 100
    npv = -amount + sum(
        projected_annual_benefit / ((1 + discount_rate) ** year)
        for year in range(1, project_horizon_years + 1)
    )
    return {
        "roi_percent": round(roi_percent, 2),
        "npv": round(npv, 2),
        "payback_months": payback_months,
        "meets_minimum_roi": roi_percent >= MINIMUM_ROI_PERCENT,
        "meets_maximum_payback": payback_months <= MAX_PAYBACK_MONTHS,
    }


def build_policy_findings(amount: float, payback_months: int, roi_percent: float) -> list[str]:
    findings = [f"Delegation of authority: {define_doi_tier(amount)['tier']} approval required."]
    if payback_months > MAX_PAYBACK_MONTHS:
        findings.append(f"Payback exceeds the {MAX_PAYBACK_MONTHS}-month corporate limit.")
    if roi_percent < MINIMUM_ROI_PERCENT:
        findings.append(f"Projected ROI is below the {MINIMUM_ROI_PERCENT:.0f}% minimum.")
    if not any("exceeds" in item or "below" in item for item in findings):
        findings.append("No breach of the configured ROI or payback guardrails was identified.")
    return findings
