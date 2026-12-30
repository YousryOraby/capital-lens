"""Streamlit interface for Capital Lens."""

import json
import html
import importlib
import os
from pydantic import ValidationError
from pathlib import Path
import sys
import streamlit as st

# Streamlit Cloud runs an entrypoint from its own subdirectory. Keep imports
# anchored at the repository root so the sibling packages resolve reliably.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.schemas import ProposalInput
from core.diagnostics import review_fallback_notice, safe_trace_content
import core.settings as settings_runtime
from core.settings import get_settings
import core.rules as rules_runtime
import agents.tools as tools_runtime
import agents.workers as worker_runtime
import infra.models as model_runtime
import infra.supervisor as supervisor_runtime
import infra.graph as graph_runtime

# Streamlit reruns the page in one process; reload local modules so edits to
# reviewers, supervisor routing, and model status are picked up together.
importlib.reload(settings_runtime)
get_settings = settings_runtime.get_settings
importlib.reload(rules_runtime)
importlib.reload(tools_runtime)
importlib.reload(model_runtime)
importlib.reload(worker_runtime)
importlib.reload(supervisor_runtime)
importlib.reload(graph_runtime)
ollama_model_available = model_runtime.ollama_model_available
run_council = graph_runtime.run_council

# Streamlit Community Cloud exposes configured secrets through ``st.secrets``
# rather than process environment variables. Bridge the model credentials before
# constructing the shared Pydantic settings object; local .env behavior stays the same.
try:
    cloud_groq_key = st.secrets.get("GROQ_API_KEY", "")
    if cloud_groq_key:
        os.environ["GROQ_API_KEY"] = str(cloud_groq_key)
except Exception:
    # No secrets file is expected during local development or demo mode.
    pass

st.set_page_config(page_title="Capital Lens | Proposal Review", page_icon="🔍", layout="wide")
st.markdown("""
<style>
  :root { color-scheme: dark; }
  .stApp { background: radial-gradient(ellipse at 14% 8%, rgba(48, 100, 245, .15), transparent 39%), radial-gradient(ellipse at 88% 24%, rgba(135, 66, 224, .12), transparent 37%), radial-gradient(ellipse at 58% 92%, rgba(28, 183, 135, .08), transparent 42%), #090b0e; background-attachment: fixed; }
  [data-testid="stHeader"] { background: rgba(9, 11, 14, .56); backdrop-filter: blur(18px) saturate(150%); }
  [data-testid="stSidebar"] { background: rgba(9, 11, 15, .67); border-right: 1px solid rgba(255, 255, 255, .09); backdrop-filter: blur(26px) saturate(145%); }
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #aab3ae; }
  .block-container { max-width: 1320px; padding-top: 1.5rem; padding-bottom: 3rem; }
  h1, h2, h3 { letter-spacing: -.035em; }
  h1 { font-size: 2.1rem !important; }
  h2 { margin-top: 1.25rem !important; }
  [data-testid="stCaptionContainer"] { color: #969f99; }
  [data-testid="stMetric"] { min-height: 116px; background: linear-gradient(145deg, rgba(255,255,255,.075), rgba(255,255,255,.018)); border: 1px solid rgba(255,255,255,.105); padding: 14px 16px; border-radius: 16px; backdrop-filter: blur(18px) saturate(145%); box-shadow: inset 0 1px 0 rgba(255,255,255,.07), 0 12px 34px rgba(0,0,0,.12); }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(1) [data-testid="stMetric"] { border-top: 2px solid #356df5; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) [data-testid="stMetric"] { border-top: 2px solid #1ebc89; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(3) [data-testid="stMetric"] { border-top: 2px solid #e6a72c; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(4) [data-testid="stMetric"] { border-top: 2px solid #9857e8; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(5) [data-testid="stMetric"] { border-top: 2px solid #e55267; }
  [data-testid="stMetricLabel"] { color: #aab3ae; }
  [data-testid="stMetricValue"] { font-size: 1.48rem; }
  [data-testid="stMetricDelta"] { font-size: .8rem; }
  div[data-testid="stForm"] { border: 1px solid rgba(255,255,255,.12); border-radius: 18px; padding: 1.3rem; background: linear-gradient(145deg, rgba(255,255,255,.065), rgba(255,255,255,.022)); backdrop-filter: blur(22px) saturate(150%); box-shadow: inset 0 1px 0 rgba(255,255,255,.065), 0 22px 55px rgba(0,0,0,.19); }
  [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-testid="stNumberInput"] input, [data-baseweb="select"] > div { background: rgba(255,255,255,.035) !important; border-color: rgba(255,255,255,.11) !important; border-radius: 11px !important; }
  div.stButton > button[kind="primaryFormSubmit"] { min-height: 48px; font-weight: 650; border: 0; background: #3268f5; }
  div.stButton > button[kind="primaryFormSubmit"]:hover { background: #4778ff; border: 0; }
  div[data-testid="stExpander"] { background: linear-gradient(135deg, rgba(255,255,255,.052), rgba(255,255,255,.018)); border: 1px solid rgba(255,255,255,.095); border-radius: 14px; backdrop-filter: blur(18px) saturate(145%); }
  div[data-testid="stAlert"] { border-radius: 12px; }
  .fc-brand { display:flex; align-items:center; gap:11px; padding: 7px 4px 18px; }
  .fc-mark { display:grid; place-items:center; width:38px; height:38px; border-radius:12px; background:#235cf0; color:white; font-size:20px; }
  .fc-brand-name { color:#f3f5f3; font-weight:750; font-size:16px; letter-spacing:.02em; }
  .fc-brand-sub { color:#737e76; font-size:10px; text-transform:uppercase; letter-spacing:.12em; }
  .fc-side-label { color:#69736d; font-size:10px; letter-spacing:.14em; font-weight:700; text-transform:uppercase; margin:18px 0 8px; }
  .fc-nav { display:block; color:#a8b0aa !important; text-decoration:none !important; padding:9px 11px; border-radius:8px; margin:3px 0; font-size:13px; }
  .fc-nav:hover { background:#151916; color:#fff !important; }
  .fc-nav-active { background:#14234a; color:#9cb8ff !important; }
  .fc-model { background:linear-gradient(140deg, rgba(255,255,255,.07), rgba(255,255,255,.025)); border:1px solid rgba(255,255,255,.1); border-radius:13px; padding:11px; color:#d7ddd9; font-size:12px; line-height:1.5; backdrop-filter:blur(18px) saturate(145%); box-shadow:inset 0 1px 0 rgba(255,255,255,.05); }
  .fc-model-dot { color:#24c58b; margin-right:6px; }
  .fc-hero { display:flex; justify-content:space-between; align-items:flex-start; gap:20px; padding:8px 0 20px; }
  .fc-eyebrow { color:#77837b; font-size:11px; letter-spacing:.15em; text-transform:uppercase; font-weight:700; }
  .fc-page-title { color:#f3f5f3; font-size:30px; font-weight:720; letter-spacing:-.045em; margin:4px 0 6px; }
  .fc-subtitle { color:#9aa49d; font-size:14px; }
  .fc-status { border:1px solid rgba(84,219,163,.24); border-radius:999px; padding:8px 13px; color:#94edc4; background:rgba(33,177,120,.1); font-size:12px; white-space:nowrap; backdrop-filter:blur(18px) saturate(150%); box-shadow:inset 0 1px 0 rgba(255,255,255,.08), 0 8px 25px rgba(25,182,125,.06); }
  .fc-card { background:linear-gradient(140deg, rgba(255,255,255,.064), rgba(255,255,255,.02)); border:1px solid rgba(255,255,255,.105); border-radius:16px; padding:17px 19px; margin:4px 0 14px; backdrop-filter:blur(20px) saturate(150%); box-shadow:inset 0 1px 0 rgba(255,255,255,.055), 0 15px 38px rgba(0,0,0,.12); }
  .fc-card-title { color:#e5eae6; font-size:14px; font-weight:650; margin-bottom:6px; }
  .fc-card-copy { color:#9ca69f; font-size:13px; line-height:1.55; }
  .fc-recommendation { background:linear-gradient(110deg, rgba(230,167,44,.09), rgba(255,255,255,.045) 45%, rgba(81,111,235,.06)); border:1px solid rgba(255,255,255,.11); border-left:3px solid #e6a72c; border-radius:16px; padding:15px 18px; margin:5px 0 12px; backdrop-filter:blur(22px) saturate(155%); box-shadow:inset 0 1px 0 rgba(255,255,255,.075), 0 14px 40px rgba(0,0,0,.16); }
  .fc-rec-label { color:#8c968f; font-size:10px; text-transform:uppercase; letter-spacing:.14em; font-weight:700; }
  .fc-rec-value { color:#f2f4f2; font-size:19px; font-weight:700; margin:3px 0; }
  .fc-rec-copy { color:#abb3ad; font-size:13px; line-height:1.5; }
  .fc-footnote { color:#6f7972; font-size:11px; border-top:1px solid #202522; padding-top:13px; margin-top:24px; }
  @media (max-width: 720px) { .fc-hero { display:block; } .fc-status { display:inline-block; margin-top:12px; } .fc-page-title { font-size:25px; } }
</style>
""", unsafe_allow_html=True)
settings = get_settings()
if settings.llm_provider.lower() == "ollama":
    model_label = f"Ollama · {settings.ollama_model}"
    model_ready = ollama_model_available(settings)
    model_notice = (f"Connected model · {model_label}" if model_ready else
                    f"Ollama model not connected: {settings.ollama_model}. Start Ollama; reviews will otherwise use deterministic demo mode.")
    model_live = model_ready
elif settings.groq_api_key:
    model_label = f"Groq configured · {settings.groq_model}"
    model_notice = f"Configured model · {model_label}"
    model_live = True
else:
    model_label = "Deterministic demo mode"
    model_notice = "Demo mode: no model key is configured. Add GROQ_API_KEY or connect a local Ollama model."
    model_live = False

with st.sidebar:
    st.markdown('<div class="fc-brand"><div class="fc-mark">🔍</div><div><div class="fc-brand-name">CAPITAL LENS</div><div class="fc-brand-sub">Proposal workspace</div></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="fc-side-label">Workspace</div>', unsafe_allow_html=True)
    st.markdown('<a class="fc-nav fc-nav-active" href="#capital-lens">▦ &nbsp; Overview</a>', unsafe_allow_html=True)
    st.markdown('<a class="fc-nav" href="#1-proposal-details">▤ &nbsp; Proposal review</a>', unsafe_allow_html=True)
    st.markdown('<a class="fc-nav" href="#3-specialist-reviews">◎ &nbsp; Specialist reviews</a>', unsafe_allow_html=True)
    st.markdown('<div class="fc-side-label">Review process</div>', unsafe_allow_html=True)
    st.markdown('<div class="fc-model">01 &nbsp; Compliance audit<br>02 &nbsp; Financial analysis<br>03 &nbsp; Market evidence<br>04 &nbsp; Council decision</div>', unsafe_allow_html=True)
    st.markdown('<div class="fc-side-label">Model</div>', unsafe_allow_html=True)
    dot = '<span class="fc-model-dot">●</span>' if model_live else '<span style="color:#e6a72c">●</span>'
    st.markdown(f'<div class="fc-model">{dot}{html.escape(model_label)}</div>', unsafe_allow_html=True)

st.markdown('<div id="capital-lens"></div>', unsafe_allow_html=True)
st.markdown(f'<div class="fc-hero"><div><div class="fc-eyebrow">Funding review workspace</div><div class="fc-page-title">Capital Lens</div><div class="fc-subtitle">A clear, traceable review for every funding proposal.</div></div><div class="fc-status">● &nbsp; {html.escape(model_label)}</div></div>', unsafe_allow_html=True)
if settings.llm_provider.lower() == "ollama":
    if ollama_model_available(settings):
        pass
    else:
        st.warning(f"Ollama model not connected: {settings.ollama_model}. Start Ollama; reviews will otherwise use deterministic demo mode.")
elif settings.groq_api_key:
    pass
else:
    st.warning(model_notice)

sample_path = Path(__file__).resolve().parents[2] / "data" / "sample_cases.json"
samples = json.loads(sample_path.read_text(encoding="utf-8"))
st.markdown('<div id="1-proposal-details"></div>', unsafe_allow_html=True)
st.subheader("Proposal details")
st.caption("Choose a sample proposal or enter your own information below.")
sample_choice = st.selectbox("Start with a sample proposal", ["Blank proposal"] + [f"{i + 1}. {case['title']}" for i, case in enumerate(samples)])
selected = samples[int(sample_choice.split(".")[0]) - 1] if sample_choice != "Blank proposal" else {}

with st.form("proposal_form"):
    left, right = st.columns(2)
    with left:
        title = st.text_input("Proposal title", selected.get("title", ""))
        department = st.text_input("Department", selected.get("department", ""))
        vendor = st.text_input("Vendor", selected.get("vendor", ""))
        amount = st.number_input("Funding requested (USD)", min_value=1.0, value=float(selected.get("amount", 25000)), step=1000.0)
        annual_benefit = st.number_input("Projected annual benefit (USD)", min_value=0.0, value=float(selected.get("projected_annual_benefit", 0)), step=1000.0)
    with right:
        payback = st.number_input("Payback (months)", min_value=1, max_value=120, value=int(selected.get("payback_months", 24)))
        horizon = st.number_input("Project horizon (years)", min_value=1, max_value=10, value=int(selected.get("project_horizon_years", 3)))
        description = st.text_area("Project description", selected.get("project_description", ""), height=130)
        market_notes = st.text_area("Market evidence and notes", selected.get("market_notes", ""), height=100)
    submitted = st.form_submit_button("Run council review", type="primary", use_container_width=True)

if submitted:
    st.session_state.pop("council_memo", None)
    st.session_state.pop("council_trace", None)
    try:
        proposal = ProposalInput(title=title, department=department, vendor=vendor, amount=amount,
            projected_annual_benefit=annual_benefit, payback_months=payback,
            project_horizon_years=horizon, project_description=description, market_notes=market_notes)
        with st.spinner("Reviewing the proposal with compliance, finance, and market specialists…"):
            memo, trace = run_council(proposal)
        st.session_state["council_memo"] = memo.model_dump(mode="json")
        st.session_state["council_trace"] = [step.model_dump(mode="json") for step in trace]
    except ValidationError as exc:
        labels = {
            "title": "Proposal title", "department": "Department", "vendor": "Vendor",
            "amount": "Funding requested", "projected_annual_benefit": "Projected annual benefit",
            "payback_months": "Payback", "project_horizon_years": "Project horizon",
            "project_description": "Project description", "market_notes": "Market evidence and notes",
        }
        messages = [f"{labels.get(error['loc'][0], str(error['loc'][0]))}: {error['msg']}" for error in exc.errors()]
        st.error("Please check the proposal details:")
        for message in messages:
            st.write(f"- {message}")
    except Exception as exc:
        st.error(f"The review could not be completed ({type(exc).__name__}). Check the model connection and try again.")

if "council_memo" in st.session_state:
    memo = st.session_state["council_memo"]
    trace = st.session_state.get("council_trace", [])
    fallback_notice = review_fallback_notice(trace, memo.get("reviews", []))
    if fallback_notice:
        st.warning(fallback_notice)
    st.divider()
    recommendation = memo["recommendation"]
    recommendation_color = {"Approve": "#20be8a", "Approve with conditions": "#e6a72c", "Revise": "#ed7d48", "Decline": "#e55267"}.get(recommendation, "#e6a72c")
    summary = html.escape(memo["executive_summary"])
    st.markdown(f'<div class="fc-recommendation" style="border-left-color:{recommendation_color}"><div class="fc-rec-label">Council recommendation</div><div class="fc-rec-value">{html.escape(recommendation)}</div><div class="fc-rec-copy">{summary}</div></div>', unsafe_allow_html=True)
    st.markdown('<div id="decision-memo"></div>', unsafe_allow_html=True)
    st.subheader("Decision overview")
    a, b, c, d, e = st.columns(5)
    a.metric("Requested", f"${memo['requested_amount']:,.0f}")
    b.metric("DOA tier", memo["doi_tier"])
    c.metric("ROI", f"{memo['financial_metrics']['roi_percent']:.1f}%")
    d.metric("NPV", f"${memo['financial_metrics']['npv']:,.0f}")
    e.metric("Payback", f"{memo['financial_metrics']['payback_months']} months")
    if memo["conditions"]:
        conditions = "".join(f"<li>{html.escape(item)}</li>" for item in memo["conditions"])
        st.markdown(f'<div class="fc-card"><div class="fc-card-title">Required conditions</div><div class="fc-card-copy"><ul>{conditions}</ul></div></div>', unsafe_allow_html=True)
    st.markdown('<div id="3-specialist-reviews"></div>', unsafe_allow_html=True)
    st.subheader("Specialist reviews")
    for review in memo["reviews"]:
        with st.expander(review["agent"]):
            st.write(review["summary"])
            for finding in review["findings"]: st.write(f"- {finding}")
            if review["risks"]:
                st.markdown("**Risks and evidence gaps**")
                for risk in review["risks"]: st.write(f"- {risk}")
            if review["evidence"]:
                st.markdown("**Evidence**")
                for evidence in review["evidence"]: st.write(f"- {evidence}")
    with st.expander("View workflow trace"):
        for step in st.session_state["council_trace"]:
            st.markdown(f"**{step['speaker']} · {step['step_type']}**  `step {step['step_id']}`")
            trace_content = safe_trace_content(step)
            st.code(trace_content, language="json" if trace_content.startswith("{") else None)
    st.download_button("Download memo JSON", json.dumps(memo, indent=2, ensure_ascii=False),
                       file_name="capital-lens-memo.json", mime="application/json")

st.markdown('<div class="fc-footnote">Decision support only · Verify source evidence and obtain required organizational approvals.</div>', unsafe_allow_html=True)
