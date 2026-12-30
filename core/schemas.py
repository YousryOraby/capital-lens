"""Typed contracts shared by the UI, agents, and orchestration graph."""

import json
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class ProposalInput(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    department: str = Field(min_length=2, max_length=100)
    vendor: str = Field(min_length=2, max_length=120)
    amount: float = Field(gt=0, description="Requested funding in USD")
    projected_annual_benefit: float = Field(ge=0, description="Estimated annual financial benefit in USD")
    payback_months: int = Field(gt=0, le=120)
    project_horizon_years: int = Field(default=3, ge=1, le=10)
    project_description: str = Field(min_length=20, max_length=5000)
    market_notes: str = Field(default="", max_length=5000)

    @field_validator("title", "department", "vendor", "project_description", "market_notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class AgentReview(BaseModel):
    agent: Literal["Compliance Auditor", "Quant Analyst", "Market Researcher"]
    summary: str
    findings: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    metrics: dict[str, float | int | bool | str] = Field(default_factory=dict)
    live_search_used: bool = False

    @field_validator("findings", "risks", "evidence", mode="before")
    @classmethod
    def normalize_review_lists(cls, value):
        # Some model responses place one finding in a string instead of a JSON array.
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value if item is not None and str(item).strip()]
        return value

    @field_validator("metrics", mode="before")
    @classmethod
    def normalize_review_metrics(cls, value):
        if value is None or value == "":
            return {}
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except ValueError:
                return {}
            return parsed if isinstance(parsed, dict) else {}
        return value


class DecisionMemo(BaseModel):
    proposal_title: str
    recommendation: Literal["Approve", "Approve with conditions", "Revise", "Decline"]
    executive_summary: str
    doi_tier: str
    requested_amount: float
    financial_metrics: dict[str, float | int | bool]
    key_findings: list[str]
    conditions: list[str] = Field(default_factory=list)
    reviews: list[AgentReview]
    run_id: str


class TraceStep(BaseModel):
    step_id: str
    speaker: str
    step_type: str
    content: str


class CouncilResult(BaseModel):
    memo: DecisionMemo
    trace: list[TraceStep]
