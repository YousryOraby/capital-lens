"""Three focused reviewers with deterministic, credential-free fallbacks."""

import json
import re
from core.rules import MAX_PAYBACK_MONTHS, MINIMUM_ROI_PERCENT, build_policy_findings
from core.schemas import AgentReview, ProposalInput
from agents.tools import calculate_project_metrics, get_corporate_policies, get_doi_tier, search_market


def _model_review(model, name: str, instruction: str, proposal: ProposalInput, facts: dict) -> AgentReview:
    if name == "Compliance Auditor":
        instruction += (" Approval status is not supplied in the proposal. Never claim that an approval was granted, "
                        "or that a person approved the proposal. State only which approver is required.")
    structured = model.with_structured_output(AgentReview)
    prompt = (
        f"You are the {name} on a corporate funding review council. {instruction}\n"
        "Use only the proposal and supplied deterministic facts. Do not invent evidence, legal requirements, or market facts. "
        "Return a concise review in the required schema.\n"
        f"Proposal: {proposal.model_dump_json()}\nVerified facts: {json.dumps(facts, ensure_ascii=False)}"
    )
    return structured.invoke(prompt).model_copy(update={"agent": name})


def compliance_review(proposal: ProposalInput, model=None) -> AgentReview:
    tier = get_doi_tier.invoke({"amount": proposal.amount})
    metrics = calculate_project_metrics.invoke({"amount": proposal.amount, "projected_annual_benefit": proposal.projected_annual_benefit,
        "payback_months": proposal.payback_months, "project_horizon_years": proposal.project_horizon_years})
    findings = build_policy_findings(proposal.amount, proposal.payback_months, metrics["roi_percent"])
    if model:
        policies = get_corporate_policies.invoke({})
        review = _model_review(model, "Compliance Auditor", "Check approval delegation, policy guardrails, and missing review evidence.", proposal, {"doi": tier, "policy_findings": findings, "corporate_policies": policies})
        unsupported_approval = re.compile(r"(?:has been approved|was approved|approved by|approval was granted|already approved)", re.IGNORECASE)
        if unsupported_approval.search(review.summary):
            review.summary = f"The request falls under {tier['tier']} authority. The proposal does not state whether approval has been granted."
        review.findings = [
            f"Approval status was not supplied. Required approver: {tier['required_approver']}."
            if unsupported_approval.search(item) else item
            for item in review.findings
        ]
        # Keep model prose from overriding deterministic policy/math results.
        policy_terms = re.compile(r"\b(?:ROI|NPV|payback|tier\s*[123]|guardrail|approval delegation)\b", re.IGNORECASE)
        review.findings = [item for item in review.findings if not policy_terms.search(item)]
        review.findings = findings + review.findings
        review.metrics = {**metrics, "amount": proposal.amount, "required_approver": tier["required_approver"]}
        review.summary = (f"The request falls under {tier['tier']} authority. "
                          f"Configured guardrails: minimum ROI {MINIMUM_ROI_PERCENT:.0f}%, "
                          f"maximum payback {MAX_PAYBACK_MONTHS} months. "
                          "Approval status was not supplied and must be confirmed before funding.")
        review.evidence.append("Approval status was not included in the proposal.")
        return review
    return AgentReview(agent="Compliance Auditor", summary=f"The request falls under {tier['tier']} authority.", findings=findings,
        risks=["This demo checks configured financial guardrails only; it does not verify legal, procurement, or vendor documentation."],
        evidence=[f"Requested amount: ${proposal.amount:,.2f}", f"Required approver: {tier['required_approver']}"])


def quantitative_review(proposal: ProposalInput, model=None) -> AgentReview:
    metrics = calculate_project_metrics.invoke({"amount": proposal.amount, "projected_annual_benefit": proposal.projected_annual_benefit,
        "payback_months": proposal.payback_months, "project_horizon_years": proposal.project_horizon_years})
    if model:
        review = _model_review(model, "Quant Analyst", "Assess the supplied financial case. Treat the supplied financial metrics as authoritative; do not recalculate or restate different figures.", proposal, metrics)
        metric_terms = re.compile(r"\b(?:ROI|NPV|payback|return on investment)\b", re.IGNORECASE)
        review.findings = [item for item in review.findings if not metric_terms.search(item)]
        review.findings = [f"ROI: {metrics['roi_percent']:.2f}%", f"NPV: ${metrics['npv']:,.2f}",
                           f"Payback: {metrics['payback_months']} months"] + review.findings
        review.summary = (f"Financial metrics from the proposal: ROI {metrics['roi_percent']:.2f}%, "
                          f"NPV ${metrics['npv']:,.2f}, and payback {metrics['payback_months']} months.")
        review.metrics = metrics
        review.evidence = [item for item in review.evidence if not metric_terms.search(item)]
        review.evidence.extend([f"ROI calculated from the proposal inputs: {metrics['roi_percent']:.2f}%",
                                f"NPV at the configured discount rate: ${metrics['npv']:,.2f}",
                                f"Payback entered in the proposal: {metrics['payback_months']} months"])
        return review
    risks = []
    if not metrics["meets_minimum_roi"]: risks.append("ROI is below the configured minimum of 20%.")
    if not metrics["meets_maximum_payback"]: risks.append("Payback is longer than the configured 24-month maximum.")
    return AgentReview(agent="Quant Analyst", summary="Financial metrics were calculated from the proposal inputs using the configured 10% discount rate.",
        findings=[f"ROI: {metrics['roi_percent']:.2f}%", f"NPV: ${metrics['npv']:,.2f}", f"Payback: {metrics['payback_months']} months"], risks=risks,
        evidence=["ROI uses total projected benefit over the stated horizon.", "NPV discounts annual benefits at 10%."], metrics=metrics)


def market_review(proposal: ProposalInput, model=None, enable_search: bool = False) -> AgentReview:
    evidence = []
    live = False
    if enable_search:
        evidence = [f"{item['title']}: {item['snippet']} ({item['url']})" for item in search_market.invoke({"query": f"{proposal.vendor} {proposal.project_description[:120]} market", "max_results": 3})]
        live = bool(evidence and "Search unavailable" not in evidence[0])
    elif proposal.market_notes:
        evidence = [proposal.market_notes]
    facts = {"provided_market_notes": proposal.market_notes, "search_results": evidence, "live_search_used": live}
    if model:
        review = _model_review(model, "Market Researcher", "Assess the market case, assumptions, and evidence gaps.", proposal, facts)
        return review.model_copy(update={"live_search_used": live, "evidence": review.evidence or evidence})
    summary = "Market notes were supplied with the proposal." if proposal.market_notes else "No market evidence was supplied; market claims need independent validation."
    risks = [] if proposal.market_notes else ["No market size, competitor, or customer evidence was supplied."]
    if enable_search and not live: risks.append("Live web search was unavailable during this run.")
    return AgentReview(agent="Market Researcher", summary=summary, findings=["Validate demand, alternatives, and vendor claims before commitment."],
        risks=risks, evidence=evidence, live_search_used=live)
