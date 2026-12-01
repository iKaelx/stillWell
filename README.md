# Personal AI Agent

A local personal planning assistant with goal management, AI-generated yearly plans,
daily task execution, memory storage, conversation history, and analytics.

## Run

Install the runtime dependencies (and test tools):

```bash
python3 -m venv venv
venv/bin/pip install -r requirements-dev.txt
```

Then start the local web app:

```bash
venv/bin/uvicorn app.web:app --reload
```

Open `http://localhost:8000`.

## Configuration

Set `GROQ_API_KEY` in `.env` to enable AI-generated plans and chat responses.

```env
GROQ_API_KEY=your_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

The SQLite database is stored at `data/personal_ai.db`.

## Tests

Run the isolated unit and app checks with:

```bash
venv/bin/python -m pytest -q
```

Tests use temporary databases and do not call the Groq API.