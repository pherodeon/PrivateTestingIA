"""Configuracion del proyecto (variables de entorno / .env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

RSS_CSV = BASE_DIR / "data" / "web" / "RssFeeds.csv"
RSS_EXTRA_CSV = BASE_DIR / "data" / "web" / "RssFinance.csv"  # no sale de data.xlsm
WEB_CSV = BASE_DIR / "data" / "web" / "WebsiteTracker.csv"
BACKFILL_CSV = BASE_DIR / "data" / "web" / "Backfill.csv"
BACKFILL_SINCE = os.getenv("BACKFILL_SINCE") or "2025-01-01"
RAW_DIR = Path(os.getenv("RAW_DIR") or BASE_DIR / "data" / "raw")

DATABASE_URL = os.getenv("DATABASE_URL", "")
# Nunca dentro de una carpeta sincronizada (OneDrive/SharePoint)
PG_DATA_DIR = Path(os.getenv("PG_DATA_DIR") or r"C:\databases\postgres_data")

# Modelo local en CPU. Trunca los textos largos: el vector representa titulo + comienzo.
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM = 384
MODEL_DIR = Path.home() / ".cache" / "fastembed"

MAX_PER_FEED = int(os.getenv("MAX_PER_FEED") or 30)
TIMEOUT = 20
WORKERS = 8
USER_AGENT = "Mozilla/5.0 (compatible; DailyPlanet/1.0; lector de noticias personal)"
