# Senti

Mide si el sentimiento de las noticias de energia anade algo sobre el simple numero de noticias.
**No genera ordenes de compra.** Lee la base de `DailyPlanet` en modo solo lectura.

```bash
uv sync --extra export
uv run --extra export senti export-encoder   # una vez: descarga y cuantiza el codificador
uv sync                                      # quita torch del entorno de diario
uv run senti ingest        # noticias + mercado
uv run senti audit         # fase 0
uv run senti score         # codificador; --scorer llm usa llama-server (config/scoring.toml)
uv run senti bench
uv run senti labels        # hoja de 400 noticias para etiquetar (columna label: -1, 0, 1)
uv run senti evaluate      # F1 frente a esas etiquetas
uv run senti features --set N,M,L
uv run senti study         # siempre a mano; solo tramo de desarrollo
uv run senti report --run <id>
uv run senti health
uv run senti backup
```

`study --open-holdout` abre el tramo posterior a `dev_end` una unica vez y exige puntuadores validados.

## Diferencias con la especificacion

- El motor de noticias usa PostgreSQL, no SQLite.
- H2 no usa **previsiones** de demanda, eolica y solar (ESIOS exige token): usa la generacion realizada
  del D-2, gas MIBGAS y `CO2.L` como sustituto del CO2. Es un control mas debil.
- No se usan fechas de resultados como control (si los dividendos).
- pandas y statsmodels en lugar de polars y linearmodels.
- El universo de `targets.toml` es estatico, no la composicion vigente en cada fecha.
- El historico se descargo a posteriori: puede incluir ediciones y le faltan articulos borrados.
