# AI Email Management Agent

A lightweight, privacy-first AI email management application built with **Python**, **Streamlit**, **LangChain**, **Ollama** (free local open-source LLM), **SQLite**, **Pandas**, **Excel (.xlsx)**, and the **Gmail API**.

---

## Features

- **Gmail OAuth 2.0 Integration**: Securely authorize your Gmail account without storing passwords, sync incoming messages without duplicates, and send replies only after explicit user confirmation.
- **AI Email Categorization**: Automatically classifies emails into `Work`, `Personal`, `Promotions`, `Social`, `Finance`, `Important`, `Spam / Unwanted`, or `Other`, with manual override support.
- **Urgency Detection**: Identifies `Critical`, `High`, `Medium`, and `Low` urgency emails (deadlines, meeting requests, payment alerts, escalations) with a clear explanation.
- **AI Reply Assistant**: Generates editable, tone-aware reply drafts (`Professional`, `Casual`, `Concise`, `Friendly`) with regenerate, copy, local draft saving, and confirmation-gated Gmail sending.
- **Thread Summarizer**: Summarizes email conversations into short summaries, discussion points, decisions, pending tasks, deadlines, action items, and people involved (cached in SQLite).
- **Dashboard & Inbox**: Real-time metrics, Pandas/Streamlit charts, full-text search, and multi-attribute filtering.
- **Excel Export**: Download filtered email reports as formatted `.xlsx` spreadsheets.
- **Prompt Injection Defense**: Email content is treated as untrusted data inside delimited tags and sanitized before LLM analysis.

---

## Project Structure

```text
AI Email Management Agent/
├── app.py                        # Streamlit entry point & navigation
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template
├── scripts/
│   └── init_db.py                # Standalone SQLite initialization script
├── src/
│   ├── config.py                 # Environment & app settings
│   ├── database/
│   │   ├── connection.py         # SQLite schema & connection helper
│   │   └── repository.py         # CRUD operations & queries
│   ├── gmail/
│   │   ├── auth.py               # Google OAuth 2.0 flow
│   │   ├── client.py             # Gmail API fetch & send with retries
│   │   └── parser.py             # MIME & HTML-to-text sanitization
│   ├── ai/
│   │   ├── llm.py                # Ollama LangChain setup & JSON parser
│   │   ├── prompts.py            # Injection-resistant prompt templates
│   │   ├── schemas.py            # Pydantic output schemas
│   │   ├── analyzer.py           # Categorization, urgency, & summary chain
│   │   ├── reply_generator.py    # Reply drafting chain
│   │   └── thread_summarizer.py  # Thread summarization chain
│   ├── services/
│   │   ├── sync_service.py       # Sync & AI caching orchestrator
│   │   └── export_service.py     # Pandas -> Excel (.xlsx) export
│   └── ui/
│       ├── styles.py             # Clean Streamlit styling
│       ├── components.py         # Reusable email cards & badges
│       └── pages/                # 8 modular Streamlit pages
└── tests/                        # Automated pytest suite
```

---

## Setup Instructions

### 1. Install Python Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

### 3. Install and Run the Local AI Model (Ollama)

1. Download and install Ollama from [https://ollama.com](https://ollama.com).
2. Pull a lightweight open-source model (default is `llama3.2:3b`, ~2 GB):

```powershell
ollama pull llama3.2:3b
```

3. Ensure Ollama is running locally (it runs as a background service at `http://localhost:11434`, or start it with `ollama serve`).

> You can change `OLLAMA_MODEL` in `.env` to any local model you prefer (e.g., `qwen2.5:3b`, `mistral`, `gemma2:2b`).

### 4. Configure Gmail OAuth 2.0

1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (or select an existing one).
3. Enable the **Gmail API** under **APIs & Services > Library**.
4. Configure the **OAuth consent screen** (External or Internal) and add your Gmail address as a **Test User** if in Testing mode.
5. Go to **APIs & Services > Credentials > Create Credentials > OAuth client ID**.
6. Choose **Desktop app**, create the client, and download the JSON file.
7. Save the downloaded file as:
   `credentials/credentials.json`

### 5. Initialize the SQLite Database

```powershell
.\.venv\Scripts\python.exe scripts/init_db.py
```

### 6. Launch the Application

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

Open the local URL shown in the terminal (usually `http://localhost:8501`), go to **Settings**, click **Connect / Authorize Gmail Account**, and then click **Sync & Analyze Emails** in the sidebar.

---

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
