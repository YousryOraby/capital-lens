# Capital Lens

Capital Lens reviews funding proposals with a compliance auditor, quantitative analyst, market researcher, and a deterministic council decision policy.

## Streamlit Community Cloud

- Entrypoint: `web/deploy/app.py`
- Python dependencies: `requirements.txt`
- Add `GROQ_API_KEY` in the app's Streamlit Cloud secrets settings to enable Groq. The app can run in deterministic demo mode without a key.
- Never commit `.env` or `.streamlit/secrets.toml`.

## Local run

```bash
streamlit run web/deploy/app.py
```

The review is decision support and does not replace professional review or required organizational approvals.
