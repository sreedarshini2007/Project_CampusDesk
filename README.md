# Student Campus Desk

An AI-powered college helpdesk demonstration built with Python, Streamlit,
SQLite, Gemini, and FastAPI. The included college documents are fictional
demonstration material and are not official institutional policies.

## Requirements

- Python 3.11 or later
- A Gemini API key for AI responses

## Install

Open a terminal in this project folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

## Configure Gemini

Copy `.env.example` to `.env` and set the values:

```dotenv
GEMINI_API_KEY=your_real_api_key
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
GEMINI_MODEL=gemini-2.5-flash
```

Keep `.env` private; it is excluded by `.gitignore`. For Streamlit Community
Cloud, add the same settings to the app's Streamlit secrets instead of
committing a `.env` file:

```toml
GEMINI_API_KEY = "your_real_api_key"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODEL = "gemini-2.5-flash"
```

The application reports which settings are missing without printing secret
values. No key is required to run the interface or the automated tests, but a
valid key is needed for document-grounded Gemini answers.

## Run the Streamlit app

```powershell
python -m streamlit run app.py
```

The app creates `campus_desk.db` in the project folder by default. Set
`CAMPUS_DESK_DB_PATH` to use another SQLite file. Chat history and complaints
are demonstration data; do not enter confidential or real student information.

## Run the REST API

In a second terminal:

```powershell
python -m uvicorn api:app --reload
```

API endpoints:

- `GET /health` — service status
- `POST /chat` — ask a document-grounded question
- `POST /complaints` — register a confirmed complaint
- `GET /docs` — interactive API documentation

Example chat request:

```json
{
  "session_key": "demo-session-001",
  "message": "What are the library rules?"
}
```

Test the API with PowerShell:

```powershell
# Health check
Invoke-RestMethod "http://127.0.0.1:8000/health"

# Ask a question
$chat = @{
    session_key = "demo-session-001"
    message = "What are the library rules?"
} | ConvertTo-Json
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/chat" `
    -Method Post `
    -ContentType "application/json" `
    -Body $chat

# Register a complaint
$complaint = @{
    category = "Library"
    description = "The library reading room requires maintenance."
} | ConvertTo-Json
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/complaints" `
    -Method Post `
    -ContentType "application/json" `
    -Body $complaint
```

The chat endpoint returns HTTP 200 with `answer` and `sources`. Invalid JSON
fields return HTTP 422, Gemini failures return HTTP 503, and database or
internal failures return HTTP 500. Complaint registration returns HTTP 201.

## Run tests

```powershell
python -m pytest
```

The automated tests use temporary SQLite databases and do not call Gemini.
See [tests/test_cases.md](tests/test_cases.md) for the SRS manual test list.

## GitHub and Streamlit Community Cloud deployment

The following steps use the GitHub website, so no Git command-line knowledge
is required.

### 1. Check the project before uploading

Make sure the project folder contains:

- `app.py`
- `backend.py`
- `ai.py`
- `db.py`
- `documents/`
- `requirements.txt`
- `.env.example`
- `.gitignore`

Do **not** upload:

- `.env`
- `.streamlit/secrets.toml`
- `campus_desk.db` or any other SQLite database
- `.venv`, `venv`, `__pycache__`, or `.pytest_cache`
- Real student data or any real API key

The `.gitignore` file excludes these local files. The repository should contain
`.env.example` and `.streamlit/secrets.toml.example`, but never real credentials.

### 2. Create a GitHub repository

1. Sign in to [GitHub](https://github.com).
2. Click the `+` button and select **New repository**.
3. Enter a repository name, such as `student-campus-desk`.
4. Choose **Public** or **Private**.
5. Do not initialize it with a README if you will upload this existing project.
6. Click **Create repository**.

### 3. Upload the project files

On the empty repository page:

1. Click **uploading an existing file**.
2. Drag the project files and folders into the upload area.
3. Include the `documents/` folder and the `docs/` folder.
4. Confirm that `.env`, `.streamlit/secrets.toml`, and `*.db` are absent.
5. Enter a commit message such as `Initial Student Campus Desk project`.
6. Click **Commit changes**.

If GitHub's web upload does not preserve the folder structure correctly, use
GitHub Desktop or Git CLI instead.

### 4. Add Gemini secrets to Streamlit Community Cloud

Do not put a real key in `app.py`, `requirements.txt`, `.env.example`, or any
file committed to GitHub.

1. Open [Streamlit Community Cloud](https://share.streamlit.io).
2. Sign in with GitHub.
3. Click **Create app**.
4. Select your repository and branch.
5. Set the main file path to `app.py`.
6. Click **Deploy**.
7. Open the app's **Settings** and then **Secrets**.
8. Paste the following TOML, replacing only the placeholder values:

```toml
GEMINI_API_KEY = "replace_with_your_gemini_api_key"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODEL = "gemini-2.5-flash"
```

9. Save the secrets and reboot the app.

The safe template is available at
[.streamlit/secrets.toml.example](.streamlit/secrets.toml.example).

### 5. Test the deployed application

After deployment:

1. Open the generated Streamlit URL.
2. Confirm that the title and introduction are visible.
3. Ask: `What are the library rules?`
4. Confirm that a response and `library_rules.txt` source appear.
5. Ask: `What is the minimum attendance requirement?`
6. Confirm that the answer does not invent a percentage.
7. Submit whitespace as a question and confirm that a validation warning appears.
8. Prepare a complaint, review it, then confirm submission.
9. Confirm that a complaint ID appears.
10. Start a new chat and return to the previous chat from the history selector.

If the app reports that Gemini is not configured, check the Streamlit Secrets
panel. If the app reports a Gemini service error, verify the key, model, and
network service. Never paste a real key into a support message or screenshot.

### Deployment limitations

- Streamlit Community Cloud hosts the Streamlit frontend in `app.py`.
- The SRS's FastAPI server is tested locally and is not automatically hosted
  by Streamlit Community Cloud.
- SQLite is suitable for demonstration but may be reset when the cloud
  application restarts. Do not rely on it for permanent production storage.
- The included documents are fictional demonstration content, not official
  college policies.

## Project layout

```text
app.py                 Streamlit chat and complaint confirmation UI
backend.py             Retrieval, chat orchestration, and complaint function
ai.py                  Gemini client and guarded complaint tool requests
db.py                  Parameterized SQLite operations
api.py                 FastAPI endpoints
documents/              Fictional sample college documents
tests/                  Automated and manual tests
docs/SRS.md             Software Requirements Specification
docs/BUILD_PROMPTS.md   Per-requirement implementation prompts
requirements.txt        Runtime and test dependencies
.env.example            Safe configuration template
.streamlit/
  secrets.toml.example  Safe Streamlit secrets template
.gitignore              Secret and generated-file exclusions
```
