# Investigacion de noticias por empresa

```bat
.venv\Scripts\python -m research Endesa --desde 2026-01-01
.venv\Scripts\python -m research "Novo Nordisk" --alias Ozempic --desde 2025-06-01
```

- Busca en la base de datos y en Google News (por meses, es + en) y deja un Markdown en `research/reports/`.
- Los nombres ambiguos o con variantes se afinan en `companies.csv`.
- No escribe en la tabla `articles`: los titulares de Google no contaminan el backtest.
- Es extractivo (sin LLM): agrupa titulares parecidos y ordena por numero de medios.
- Filtra opinion y cotizacion (`--con-bolsa` para conservarlas) y destaca los hitos con 3 o mas medios.
