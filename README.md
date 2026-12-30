# Capital Lens

**A traceable, multi-agent workspace for reviewing funding proposals.**

Capital Lens turns a funding proposal into a structured review. A supervisor coordinates three specialist reviewers—Compliance Auditor, Quant Analyst, and Market Researcher—and combines their findings into a decision memo with risks, conditions, metrics, and a workflow trace.

> **Decision support only.** Review the evidence and obtain required approvals before acting on any recommendation.

**Live demo:** https://capital-lens.streamlit.app/  
**Source:** https://github.com/YousryOraby/capital-lens

## What it does

- Collects the requested amount, expected annual benefit, payback period, project horizon, vendor, and supporting notes.
- Checks proposals against configured policy and approval rules.
- Calculates ROI, NPV, and payback using deterministic application logic.
- Reviews supplied market evidence and can optionally search the web when enabled.
- Produces a consolidated recommendation and exports the memo as JSON.
- Runs with Groq, optional Ollama, or deterministic demo behavior when no model is configured.

## Review workflow

```text
Proposal details
       ↓
Council Supervisor → Compliance Auditor
                 → Quant Analyst
                 → Market Researcher
       ↓
Decision memo + evidence, risks, conditions, and trace
```

## Technology

Python · Streamlit · LangGraph · LangChain · Pydantic · Groq · Docker · Docker Compose. LangSmith tracing is available through configuration.

## Run locally

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
./.venv/Scripts/Activate.ps1
pip install -r requirements.txt
streamlit run web/deploy/app.py
```

On macOS or Linux, activate the environment with source .venv/bin/activate. Streamlit prints the local URL, usually http://localhost:8501.

## Configure the model

For model-backed reviews, add secrets in Streamlit Community Cloud under App settings → Secrets, or set environment variables locally:

```toml
LLM_PROVIDER = "groq"
GROQ_API_KEY = "your-groq-api-key"
```

Keep API keys private. If no model key is available, the app uses deterministic demo reviews. Optional web search is controlled by ENABLE_WEB_SEARCH; without it, the market reviewer works from the notes entered with the proposal and does not verify current market facts.

## Docker

Build and start the local container with Docker Compose:

```bash
docker compose up --build
```

Open http://localhost:7863. Compose maps that host port to container port 7860. The hosted demo remains on Streamlit Community Cloud; Hugging Face Spaces is an optional Docker deployment target, not the current demo.

## Project layout

- agents/ — specialist reviewers and tools
- core/ — schemas, settings, policy rules
- data/ — sample proposals
- infra/ — model setup, workflow orchestration, tracing
- web/deploy/ — Streamlit app
- main.py — command-line entry point

## Scope

The app analyzes user-provided proposal details, configured policy rules, and any enabled model or search integrations. It does not guarantee that claims or external information are accurate or current. Verify important evidence before making a real funding decision.

## بالعربي

**Capital Lens** مساحة لمراجعة مقترحات التمويل. المشرف بيوزّع المقترح على ثلاثة وكلاء: الالتزام، والتحليل المالي، ومراجعة أدلة السوق؛ وبعدها بيجمع النتائج في توصية موحّدة مع المخاطر والشروط وسجل الخطوات. الديمو الحالي على Streamlit Community Cloud، وDocker جاهز للتشغيل المحلي أو لاستضافة تدعم Docker. النتائج للمساندة، ولازم تتراجع الأدلة والموافقات قبل أي قرار فعلي.
