# Uso

```bat
uv venv --python 3.12 .venv
uv pip install -r requirements.txt --python .venv
copy .env.example .env      :: opcional (RAW_DIR = carpeta de SharePoint)
run.bat                     :: descarga + ingesta
.venv\Scripts\python search.py "precio de la electricidad"
```

- Fuentes: `data/web/RssFeeds.csv` y `WebsiteTracker.csv` (solo filas con `exe=1`).
- Sin `DATABASE_URL` se usa un PostgreSQL embebido en `C:\databases\postgres_data`.
- Embeddings: MiniLM multilingue en CPU, 384 dimensiones (no 1536). Solo cubre titulo y comienzo del texto.

## Programar cada dia a las 07:00

```bat
schtasks /Create /TN DailyPlanet /SC DAILY /ST 07:00 /TR "\"E:\Angel\_ARM\_IAs\GIT\PrivateTestingIA\DailyPlanet\run.bat\""
```

## Historico y backtest

- `backfill.py` descarga desde `BACKFILL_SINCE` (por defecto 2025-01-01) las fuentes de `data/web/Backfill.csv`; `run.bat` lo ejecuta tambien a diario en modo incremental.
- Columnas extra: `source`, `lang`, `downloaded_at`, `modified_at`.
- Para backtest: el historico se descargo a posteriori. Filtra por `published_at`, y ten en cuenta que el texto puede haberse editado despues (`modified_at`) y que las noticias borradas no estan.
