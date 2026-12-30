"""LLM-routed supervisor used when a live model is configured."""

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph_supervisor import create_supervisor
from agents.workers import compliance_review, market_review, quantitative_review
from agents.tools import calculate_project_metrics
from core.schemas import AgentReview, ProposalInput, TraceStep
from core.settings import Settings
from infra.tracing import new_step_id


WORKERS = {
    "compliance_auditor": "Compliance Auditor",
    "quant_analyst": "Quant Analyst",
    "market_researcher": "Market Researcher",
}


def _worker(worker_id, model, settings: Settings):
    name = WORKERS[worker_id]
    reviewer = {
        "Compliance Auditor": lambda proposal: compliance_review(proposal, model=model),
        "Quant Analyst": lambda proposal: quantitative_review(proposal, model=model),
        "Market Researcher": lambda proposal: market_review(proposal, model=model, enable_search=settings.enable_web_search),
    }[name]
    graph = StateGraph(MessagesState)

    def review_node(state: MessagesState):
        proposal_message = next((message for message in reversed(state["messages"])
                                 if getattr(message, "type", "") == "human" and isinstance(message.content, str)), None)
        if proposal_message is None:
            raise ValueError(f"{name} did not receive the proposal.")
        content = proposal_message.content.strip()
        if content.startswith("Proposal JSON:"):
            content = content.removeprefix("Proposal JSON:").strip()
        proposal = ProposalInput.model_validate_json(content)
        review = reviewer(proposal)
        review = review.model_copy(update={"agent": name})
        return {"messages": [AIMessage(content=review.model_dump_json(), name=name)]}

    graph.add_node("review", review_node)
    graph.add_edge(START, "review")
    graph.add_edge("review", END)
    return graph.compile(name=worker_id)


def run_supervisor_review(proposal: ProposalInput, model, settings: Settings) -> tuple[list[AgentReview], list[TraceStep]]:
    """Route to all three reviewers using LangGraph's create_supervisor pattern."""
    agents = [
        _worker("compliance_auditor", model, settings),
        _worker("quant_analyst", model, settings),
        _worker("market_researcher", model, settings),
    ]
    supervisor = create_supervisor(
        agents=agents,
        model=model,
        supervisor_name="Council Supervisor",
        output_mode="full_history",
        parallel_tool_calls=False,
        prompt=(
            "You coordinate a financial proposal council. Delegate the same proposal to each of the three reviewers: "
            "compliance_auditor, quant_analyst, and market_researcher. Call each reviewer exactly once, in that order. "
            "Pass the original proposal JSON unchanged. After all reviews return, give a short completion note. "
            "Do not make the funding decision; the deterministic council policy will do that."
        ),
    ).compile()
    result = supervisor.invoke({"messages": [HumanMessage(content=f"Proposal JSON: {proposal.model_dump_json()}")]},
                               config={"recursion_limit": settings.max_agent_steps})
    reviews = []
    trace = [TraceStep(step_id=new_step_id(), speaker="Council Supervisor", step_type="assignment",
                       content="Delegated the proposal to compliance, quantitative, and market review.")]
    wanted = {"Compliance Auditor", "Quant Analyst", "Market Researcher"}
    for message in result["messages"]:
        if getattr(message, "type", "") != "ai" or not isinstance(getattr(message, "content", None), str):
            continue
        try:
            review = AgentReview.model_validate_json(message.content)
        except Exception:
            continue
        if review.agent in wanted and review.agent not in {item.agent for item in reviews}:
            reviews.append(review)
            trace.append(TraceStep(step_id=new_step_id(), speaker=review.agent, step_type="review", content=review.model_dump_json()))
    missing = wanted - {review.agent for review in reviews}
    if missing:
        # Small local models can omit a handoff even when prompted to call every
        # reviewer. Retry the missing specialist directly before using a fallback.
        from agents.workers import compliance_review, market_review, quantitative_review

        model_workers = {
            "Compliance Auditor": lambda: compliance_review(proposal, model=model),
            "Quant Analyst": lambda: quantitative_review(proposal, model=model),
            "Market Researcher": lambda: market_review(proposal, model=model, enable_search=settings.enable_web_search),
        }
        deterministic_workers = {
            "Compliance Auditor": lambda: compliance_review(proposal),
            "Quant Analyst": lambda: quantitative_review(proposal),
            "Market Researcher": lambda: market_review(proposal, enable_search=settings.enable_web_search),
        }
        for name in ("Compliance Auditor", "Quant Analyst", "Market Researcher"):
            if name in missing:
                try:
                    review = model_workers[name]()
                    step_type = "review_recovery"
                    trace_content = f"Supervisor omitted this reviewer; completed it with the configured model. {review.model_dump_json()}"
                except Exception as exc:
                    review = deterministic_workers[name]()
                    step_type = "review_fallback"
                    trace_content = (f"Supervisor omitted this reviewer and its direct model review failed "
                                     f"({type(exc).__name__}); used deterministic review. {review.model_dump_json()}")
                reviews.append(review)
                trace.append(TraceStep(step_id=new_step_id(), speaker=name, step_type=step_type, content=trace_content))
    # Keep computed figures and tool-use claims tied to what actually ran.
    metrics = calculate_project_metrics.invoke({
        "amount": proposal.amount,
        "projected_annual_benefit": proposal.projected_annual_benefit,
        "payback_months": proposal.payback_months,
        "project_horizon_years": proposal.project_horizon_years,
    })
    reviews = [
        review.model_copy(update={
            "metrics": metrics if review.agent == "Quant Analyst" else review.metrics,
            "live_search_used": review.live_search_used if settings.enable_web_search else False,
        })
        for review in reviews
    ]
    order = {name: index for index, name in enumerate(("Compliance Auditor", "Quant Analyst", "Market Researcher"))}
    reviews.sort(key=lambda review: order[review.agent])
    return reviews, trace
