---
title: Capital Lens
emoji: 🧭
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---

# Capital Lens

**A traceable, multi-agent workspace for reviewing funding proposals.**

Capital Lens turns a proposal into a structured review that decision-makers can inspect. Three specialist reviewers assess policy fit, financial value, and market context; a supervisor combines their work into a decision memo with findings, risks, conditions, and a run trace.

> **Decision support only.** Capital Lens helps organize a review. It does not replace financial, legal, or investment advice, source verification, or required organizational approvals.

**Try the app:** [capital-lens.streamlit.app](https://capital-lens.streamlit.app/)

## What it does

- Accepts proposal details such as department, vendor, requested funding, expected annual benefit, payback period, project horizon, and market notes.
- Runs three focused reviews:
  - **Compliance Auditor** checks the proposal against configured policy and approval rules.
  - **Quant Analyst** calculates financial metrics using deterministic formulas.
  - **Market Researcher** reviews supplied market notes and can use optional web search when enabled.
- Produces a consolidated recommendation: **Approve**, **Approve with conditions**, **Revise**, or **Decline**.
- Shows the reviewers’ findings, risks, evidence, financial metrics, and workflow trace.
- Exports the resulting memo as JSON.
- Supports Groq, optional local Ollama, and a deterministic demo mode when no model is configured.

## How a review flows

```text
Proposal details
       ↓
Supervisor coordinates specialist reviewers
       ├── Compliance Auditor
       ├── Quant Analyst
       └── Market Researcher
       ↓
Policy checks + deterministic financial calculations
       ↓
Consolidated decision memo + trace
```

The model can help interpret and summarize review inputs. Financial calculations and configured policy thresholds are handled in application code so those outputs remain inspectable and repeatable.

## Run locally

### Requirements

- Python 3.11 or newer
- A Groq API key for model-backed reviews; without one, the app starts in deterministic demo mode

### Setup

```bash
git clone https://github.com/YousryOraby/capital-lens.git
cd capital-lens
python -m venv .venv
```

Activate the environment, then install dependencies:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
```

Start the app:

```bash
streamlit run web/deploy/app.py
```

Open the local address printed by Streamlit, usually `http://localhost:8501`.

## Configuration

Set secrets in your shell or in Streamlit Community Cloud under **App settings → Secrets**. Use valid TOML syntax:

```toml
LLM_PROVIDER = "groq"
GROQ_API_KEY = "your-groq-api-key"
```

Optional settings:

| Setting | Purpose |
| --- | --- |
| `LLM_PROVIDER` | Selects the configured model provider, such as `groq` or `ollama`. |
| `GROQ_API_KEY` | Enables Groq-backed reviews. Keep this private. |
| `ENABLE_WEB_SEARCH` | Enables optional live search for market context when set to `true`. |

Web search is optional. If it is disabled, the market reviewer uses the market notes supplied with the proposal and should not be treated as having independently verified current market information. A working app without a model key uses deterministic demo reviews; those are demonstrations, not AI-generated analysis.

## Deploy with Docker

Build and run the same container locally before deployment:

```bash
docker compose up --build
```

Open `http://localhost:7863`. Compose maps local port `7863` to the app’s container port `7860`. The service is named `app` and its container is `capital-lens-milestone2`.

For Hugging Face Spaces, create a new Space with the **Docker** SDK and push this repository to it. The Space reads the Docker SDK metadata above and exposes the app on port `7860`. Add `GROQ_API_KEY` in the Space settings under **Variables and secrets**; never commit credentials.

The same repository can also run on Streamlit Community Cloud with `web/deploy/app.py` as its entry point, but Docker Spaces is the deployment path demonstrated in the Milestone 2 videos.

Never commit `.env`, `secrets.toml`, or API keys to GitHub.

## Project structure

```text
agents/       Specialist reviewers and their tools
core/         Shared schemas, settings, and deterministic review rules
data/         Sample proposal cases
infra/        Model setup, workflow orchestration, and tracing
web/deploy/   Streamlit application entry point
main.py       Command-line entry point
```

## Current scope and data notes

Capital Lens reviews funding proposals using the information entered by the user, configured policy rules, and any enabled model or search integrations. It does not automatically validate every claim or guarantee that external information is current. Reviewers should inspect cited evidence and confirm important facts before acting on a recommendation.

## License

No license has been added yet. All rights are reserved unless a license is included in this repository.

---

### ملخص بالعربي

**Capital Lens** مساحة لمراجعة مقترحات التمويل. بتنسّق بين ثلاثة مراجعين متخصصين في الالتزام، والتحليل المالي، والسوق، وبعدها بتعرض توصية موحّدة مع المخاطر والشروط وسجل خطوات المراجعة. تقدر تشغّله محليًا داخل Docker أو تنشره على Hugging Face Spaces بنمط Docker. من غير مفتاح نموذج بيشتغل بوضع تجريبي حتمي؛ لذلك لازم تراجع الأدلة والبيانات بنفسك قبل اتخاذ أي قرار.
