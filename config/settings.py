from pathlib import Path
from dotenv import load_dotenv
import os


# ============================================================
# PROJECT PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

DATABASE_PATH = DATA_DIR / "personal_ai.db"

CHROMA_DIR = DATA_DIR / "chroma"


# Create directories if they don't exist
DATA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv(BASE_DIR / ".env")


# ============================================================
# LLM CONFIGURATION
# ============================================================

LLM_PROVIDER = os.getenv(
    "LLM_PROVIDER",
    "groq"
)

GROQ_API_KEY = os.getenv(
    "GROQ_API_KEY"
)

GROQ_MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b"


# ============================================================
# DATABASE
# ============================================================

DATABASE_URL = f"sqlite:///{DATABASE_PATH}"


# ============================================================
# APPLICATION
# ============================================================

APP_NAME = "Personal AI Agent"

DEBUG = os.getenv(
    "DEBUG",
    "True"
).lower() == "true"