"""Configuration management for GetProject."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(Path(__file__).parent.parent / ".env")

# API Keys
PAGESPEED_API_KEY: str = os.getenv("PAGESPEED_API_KEY", "")
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# Pipeline Settings
LEADS_PER_RUN: int = int(os.getenv("LEADS_PER_RUN", "20"))
MIN_OPPORTUNITY_SCORE: float = float(os.getenv("MIN_OPPORTUNITY_SCORE", "60"))
EXPORT_DIR: Path = Path(__file__).parent.parent / os.getenv("EXPORT_DIR", "exports")
DB_PATH: Path = Path(__file__).parent.parent / os.getenv("DB_PATH", "data/getproject.db")

# Scraping Settings
REQUEST_TIMEOUT: int = 15  # seconds
REQUEST_DELAY_MIN: float = 1.0  # seconds between requests
REQUEST_DELAY_MAX: float = 3.0
USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

# Ensure directories exist
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
