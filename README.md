# 🌱 stillWell: Personal AI Agent

**Make room for what matters.** A local planning assistant that helps you turn long-term goals into daily action.

## Features

- 🎯 **Goal management** with start dates, deadlines and status
- 🗓️ **AI-generated yearly plans**
- ✅ **Daily task execution** with progress, hours, difficulty, energy, motivation and notes
- 🧠 **Memory storage** for facts, preferences, experiences and achievements
- 💬 **AI chat** with conversation history
- 📊 **Analytics** to follow your progress

## Tech stack

Python · Starlette · Uvicorn · SQLAlchemy · SQLite · Pydantic · LangChain · Groq · HTML, CSS and JavaScript

## Getting started

### 1. Clone the repository

```bash
git clone https://github.com/iKaelx/stillWell.git
cd stillWell
```

### 2. Install dependencies

macOS / Linux:

```bash
python3 -m venv venv
venv/bin/pip install -r requirements-dev.txt
```

Windows:

```powershell
python -m venv venv
venv\Scripts\pip install -r requirements-dev.txt
```

### 3. Configure AI features

Create a `.env` file in the project folder:

```env
GROQ_API_KEY=your_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

`GROQ_API_KEY` enables AI-generated plans and chat responses.

### 4. Start the app

macOS / Linux:

```bash
venv/bin/uvicorn app.web:app --reload
```

Windows:

```powershell
venv\Scripts\uvicorn app.web:app --reload
```

Open <http://localhost:8000>.

## Data

The SQLite database is stored locally at `data/personal_ai.db`. AI features send requests to the Groq API.

## Tests

macOS / Linux:

```bash
venv/bin/python -m pytest -q
```

Windows:

```powershell
venv\Scripts\python -m pytest -q
```

Tests use temporary databases and do not call the Groq API.
