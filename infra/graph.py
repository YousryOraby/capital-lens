"""Supervisor-led review workflow, compiled as a LangGraph state graph."""

from typing import TypedDict
from uuid import uuid4
from langgraph.graph import END, START, StateGraph
from core.schemas import AgentReview, DecisionMemo, ProposalInput, TraceStep
from core.rules import calculate_financial_metrics, define_doi_tier
from core.settings import get_settings
from infra.models import build_chat_model
from infra.tracing import configure_tracing, new_step_id
from infra.supervisor import run_supervisor_review
from agents.workers import compliance_review, market_review, quantitative_review


class CouncilState(TypedDict, total=False):
    proposal: ProposalInput
    run_id: str
    reviews: list[AgentReview]
    trace: list[TraceStep]
    memo: DecisionMemo


def _build_memo(proposal: ProposalInput, reviews: list[AgentReview], run_id: str) -> DecisionMemo:
    metrics = calculate_financial_metrics(proposal.amount, proposal.projected_annual_benefit, proposal.payback_months,
                                          project_horizon_years=proposal.project_horizon_years)
    concerns = [risk for review in reviews for risk in review.risks]
    concerns += [finding for review in reviews for finding in review.findings
                 if "breach" in finding.lower() or "below" in finding.lower() or "exceeds" in finding.lower()]
    has_blocker = not metrics["meets_minimum_roi"] or not metrics["meets_maximum_payback"]
    conditions = [f"Obtain {define_doi_tier(proposal.amount)['required_approver']} approval."]
    if not proposal.market_notes:
        conditions.append("Provide independently verifiable customer demand and competitor evidence.")
    if has_blocker:
        conditions.append("Update the business case to meet ROI and payback guardrails before resubmission.")
    recommendation = "Revise" if has_blocker else ("Approve with conditions" if concerns or conditions else "Approve")
    return DecisionMemo(proposal_title=proposal.title, recommendation=recommendation,
        executive_summary=(f"The council recommends {recommendation.lower()} for {proposal.title}. "
            f"The request is ${proposal.amount:,.0f} with {metrics['roi_percent']:.1f}% projected ROI and "
            f"{metrics['payback_months']} month payback. Review the conditions and evidence gaps before committing funds."),
        doi_tier=define_doi_tier(proposal.amount)["tier"], requested_amount=proposal.amount,
        financial_metrics=metrics, key_findings=[finding for review in reviews for finding in review.findings],
        conditions=conditions, reviews=reviews, run_id=run_id)


def run_council(proposal: ProposalInput, settings=None) -> tuple[DecisionMemo, list[TraceStep]]:
    settings = settings or get_settings()
    configure_tracing(settings)
    model = build_chat_model(settings)
    run_id = str(uuid4())

    supervisor_failure = None
    if model is not None:
        try:
            reviews, trace = run_supervisor_review(proposal, model, settings)
            memo = _build_memo(proposal, reviews, run_id)
            trace.append(TraceStep(step_id=new_step_id(), speaker="Council Supervisor", step_type="decision", content=memo.model_dump_json()))
            return memo, trace
        except Exception as exc:
            # The deterministic LangGraph path below keeps local and provider outages usable.
            supervisor_failure = f"LLM supervisor route failed ({type(exc).__name__}): {str(exc)[:240]}"

    def supervisor(state: CouncilState):
        msg = "Supervisor assigned the proposal to compliance, quantitative, and market review."
        trace = [TraceStep(step_id=new_step_id(), speaker="Supervisor", step_type="assignment", content=msg)]
        if supervisor_failure:
            trace.append(TraceStep(step_id=new_step_id(), speaker="Council Supervisor", step_type="fallback", content=supervisor_failure))
        return {"reviews": [], "trace": trace}

    def reviewer(name, fn):
        def node(state: CouncilState):
            try:
                review = fn(state["proposal"], model=model) if model is not None else fn(state["proposal"])
            except Exception as exc:
                # Preserve availability if a provider or structured-output call fails.
                review = fn(state["proposal"])
                review.risks.append(f"Model review unavailable ({exc.__class__.__name__}); deterministic review used.")
            return {"reviews": state.get("reviews", []) + [review],
                    "trace": state.get("trace", []) + [TraceStep(step_id=new_step_id(), speaker=name, step_type="review", content=review.model_dump_json())]}
        return node

    def market_node(state: CouncilState):
        review = market_review(state["proposal"], enable_search=settings.enable_web_search)
        if model is not None:
            try: review = market_review(state["proposal"], model=model, enable_search=settings.enable_web_search)
            except Exception as exc: review.risks.append(f"Model review unavailable ({exc.__class__.__name__}); deterministic review used.")
        return {"reviews": state.get("reviews", []) + [review], "trace": state.get("trace", []) + [TraceStep(step_id=new_step_id(), speaker=review.agent, step_type="review", content=review.model_dump_json())]}

    def synthesize(state: CouncilState):
        reviews = state.get("reviews", [])
        memo = _build_memo(proposal, reviews, run_id)
        return {"memo": memo, "trace": state.get("trace", []) + [TraceStep(step_id=new_step_id(), speaker="Supervisor", step_type="decision", content=memo.model_dump_json())]}

    graph = StateGraph(CouncilState)
    graph.add_node("supervisor", supervisor)
    graph.add_node("compliance", reviewer("Compliance Auditor", compliance_review))
    graph.add_node("quant", reviewer("Quant Analyst", quantitative_review))
    graph.add_node("market", market_node)
    graph.add_node("synthesis", synthesize)
    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "compliance")
    graph.add_edge("compliance", "quant")
    graph.add_edge("quant", "market")
    graph.add_edge("market", "synthesis")
    graph.add_edge("synthesis", END)
    result = graph.compile().invoke({"proposal": proposal, "run_id": run_id})
    return result["memo"], result["trace"]
