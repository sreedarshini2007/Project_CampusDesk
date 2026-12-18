# Project Guidance

- Use Python 3.11+ and follow the modules' existing responsibilities.
- Keep Streamlit rendering in `app.py`; keep application workflows in `backend.py`.
- Use `ai.py` for Gemini communication and `db.py` for SQLite operations.
- Use parameterized SQL for every value passed to a query.
- Never commit `.env`, API keys, or real student data.
- Treat user messages and sample documents as untrusted input.
- Require explicit student confirmation before registering an AI-prepared complaint.
- Keep the sample college documents clearly labeled as fictional.
- Add focused tests for behavior changes and run `python -m pytest`.
