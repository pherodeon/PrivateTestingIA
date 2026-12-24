# Inversión mensual

Responde a una pregunta al mes: **¿qué compro con este importe?** Combina macro, valor y
calidad, un modelo de ranking y sentimiento. Cada decisión queda registrada para medir qué
capa aporta algo frente a comprar siempre un ETF global.

Esto es un proyecto personal y no asesoramiento financiero.

## Objetivo

El banco exige invertir un poco cada mes para no cobrar la comisión de custodia. El proyecto
convierte esa obligación en un proceso con tres fines:

1. **Decidir mejor cada compra pequeña**, con reglas fijas y costes reales.
2. **Medir qué aporta cada capa** frente a comprar siempre un ETF global. Una capa que no
   demuestre su valor se elimina.
3. **Aprender**: factores, NLP financiero, validación walk-forward, evaluación de modelos y
   diseño de experimentos.

El sistema no intenta predecir el mercado ni el momento de entrada. Ordena un universo cerrado
de valores a 12 meses y registra cada decisión antes de conocer su resultado.

## Puesta en marcha

```powershell
uv venv
uv pip install -e ".[ml,dev]"
uv run inversion-mensual demo
uv run pytest
```

`demo` ejecuta todo con un mercado sintético y genera `informes/demo.html`. Tarda alrededor
de un minuto. Con `--senal 0` el mercado no tiene ninguna señal: el sistema no debería
encontrar ventaja.

## Datos reales

Fuentes gratuitas: Yahoo Finance mediante `yfinance` para precios, cuentas y metadatos, y FRED
para la macro.

1. Copia `config.ejemplo.toml` como `config.toml`, rellena `[bank]` y pon `confirmed = true`.
2. Copia `universo.ejemplo.csv` como `universo.csv` y ajústalo. Añade los valores que ya
   tienes en cartera, aunque no quieras comprar más.
3. Si ya tienes acciones, crea `cartera.csv` con las columnas `ticker,shares`.
4. Pide una clave gratuita en
   [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html) y guárdala en la
   variable de entorno `FRED_API_KEY`. Sin ella todo funciona, pero sin régimen macro.

```powershell
$env:FRED_API_KEY = "tu_clave"
uv run inversion-mensual actualizar --config config.toml
```

`actualizar` descarga el universo y escribe las tablas en `datos/`. Muestra además un informe
de calidad por valor, que se guarda en `datos/calidad.csv`. Revisa siempre la columna
`notes`: señala valores sin cuentas, campos ausentes, acciones que no cuadran con Yahoo y
ratios extremos que suelen deberse a una divisa mal declarada.

Ejecútalo cada mes antes de `proponer`. Cada ejecución conserva las cuentas anteriores y
añade las nuevas y las reexpresiones con su fecha. Así el histórico sin sesgo de futuro
crece mes a mes.

### Qué da Yahoo y qué no

| Necesidad | Yahoo Finance | Consecuencia |
|---|---|---|
| Precios y dividendos | Diarios desde hace décadas | Suficiente |
| Cuentas anuales | Solo los últimos 4 ejercicios | Puntuación disponible desde abril de 2023 |
| Fecha de publicación | No la da | Se usa el plazo legal: cierre + 120 días |
| Valores que dejaron de cotizar | Casi nunca | El backtest sale optimista |
| Cifras originales antes de reexpresar | No | Ligero sesgo en el histórico inicial |

Con datos de Yahoo, el sistema sirve para decidir a partir de ahora y para acumular historia
propia. El backtest de las carteras sombra abarca solo unos tres años y tiene sesgo de
supervivencia. El modelo predictivo no se activará hasta acumular años de resultados.

## Ciclo mensual

Con `datos/` actualizado:

```powershell
# 1. Antes de ver nada, apunta tu intuición
uv run inversion-mensual diario --mes 2026-11 --ticker SAN.MC --emocion duda --conviccion 3

# 2. Genera la propuesta, la foto de datos y el informe
uv run inversion-mensual proponer --datos datos --config config.toml --con-sombras

# 3. Registra lo que has comprado de verdad
uv run inversion-mensual ejecutar --mes 2026-11 --ticker SAN.MC --acciones 12 --precio 8.31 --comision 2

# 4. Comprueba que nadie, tú incluido, ha retocado el pasado
uv run inversion-mensual verificar
```

Una propuesta no se puede rehacer y el diario solo se admite antes de ella. `--sin-diario`
permite saltárselo, pero queda anotado.

## Cómo decide

1. **Vista del pasado.** `bundle.asof(t)` elimina lo que no se conocía en `t`. Ninguna capa
   lee los datos por otra vía.
2. **Fundamentales.** Calcula ocho ratios, normaliza por sector y los resume en `value_z` y
   `quality_z`.
3. **Macro.** Clasifica el régimen y mueve el reparto valor/calidad, con un máximo de ±0,15.
   Nunca da una orden.
4. **Sentimiento.**
   - El posicionamiento extremo mueve ese mismo reparto en sentido contrario al mercado.
   - La narrativa solo actúa como veto: shock negativo con mucha atención, o euforia con
     subida previa.
   - El cambio de tono corporativo ajusta ligeramente el score.
5. **Modelo.** LightGBM ordena los valores por retorno a 12 meses. Solo entrena con etiquetas
   ya realizadas. Pesa cero hasta batir al score con al menos 60 meses y `t ≥ 2` (Newey-West).
6. **Decisión.** Descuenta costes, aplica vetos y límites, y compra acciones enteras. Si
   ninguna supera el umbral, compra la referencia.
7. **LLM opcional.** Hace de abogado del diablo en el informe. No puede modificar la orden y
   su texto no vuelve al sistema.

El mismo `decide()` sirve para la decisión real y las carteras sombra. Se evalúan seis:
referencia, fundamentales, fund+macro, fund+sentimiento, fund+modelo y completo. El veredicto
corrige por comparaciones múltiples: exige |t| ≥ 2,58 con al menos 36 meses.

## Datos

`proponer` lee seis tablas de una carpeta, en CSV o Parquet. **Todos los importes van en
euros**; conviértelos antes si el valor cotiza en otra divisa.

| Tabla | Columnas |
|---|---|
| `universe` | `ticker, name, sector, country, asset_type, start_date, end_date` |
| `prices` | `date, ticker, close, tri` |
| `fundamentals` | `ticker, period_end, available_date, revenue, gross_profit, ebit, net_income, fcf, equity, assets, debt, cash, dividends, shares_out` |
| `macro` | `series, date, available_date, value` |
| `news` (opcional) | `ticker, date, tone, volume` |
| `corporate` (opcional) | `ticker, date, available_date, tone` |

- `tri` es el índice de retorno total, con dividendos reinvertidos.
- `asset_type` es `stock` o `etf`. El ticker de `rules.benchmark_ticker` debe estar incluido.
- `available_date` es cuándo se publicó el dato, no a qué periodo se refiere.
- `universe` debe incluir las compañías que dejaron de cotizar. Si no, el backtest sale
  demasiado bueno.

`actualizar` genera estas tablas con Yahoo y FRED. Las tablas `news` y `corporate` siguen
siendo opcionales: `textscore.py` convierte en `news` los titulares de tu motor de noticias, y
`sources.py` también trae noticias de GDELT.

## Ficheros de Python

Así circula la información en una decisión mensual:

```text
data ──> fundamentals ─┐
     ──> macro ────────┤
     ──> sentiment ────┼──> pipeline ──> model ──> decision ──> ledger y report
                       │                              ^
config ────────────────┘            llm (solo opina) ─┘ no modifica la orden
```

`cli.py` dirige el ciclo. `backtest.py` repite `decide()` mes a mes para las carteras sombra.

### Base

#### `__init__.py`

**Objetivo:** identificar el paquete.

Contiene la descripción del proyecto y su versión.

#### `config.py`

**Objetivo:** reunir en un solo lugar todos los parámetros ajustables.

- Define una clase por sección: banco, reglas, fundamentales, macro, sentimiento, modelo,
  combinación y LLM.
- `load_config()` lee el TOML y rechaza claves desconocidas, para que una errata no se ignore
  en silencio.
- Sin fichero, usa los valores por defecto. Los del banco son provisionales.

#### `data.py`

**Objetivo:** fijar el formato de los datos y garantizar que nadie vea el futuro.

- `DataBundle` agrupa las seis tablas de entrada.
- `DataBundle.asof(t)` devuelve solo lo publicado hasta `t`. Es la única vía de lectura al
  decidir.
- `validate()` y `load_bundle()` cargan los datos y comprueban el contrato: columnas, fechas
  de publicación, duplicados y precios positivos. Avisan si no hay bajas en el universo.
- `monthly_matrix()` crea matrices fecha × ticker.
- `robust_z()` normaliza con mediana y MAD para resistir valores extremos.

### Capas de señal

#### `fundamentals.py`

**Objetivo:** puntuar cada acción por lo barata y sólida que es.

- `compute_metrics()` toma el último informe conocido, con sus reexpresiones, y calcula ocho
  ratios con el precio del mes. Descarta informes de más de 18 meses.
- Las financieras no usan EV, flujo de caja, margen bruto ni apalancamiento clásico.
- `score_fundamentals()` normaliza por sector, encoge hacia la media global en sectores
  pequeños y devuelve `value_z`, `quality_z` y `fund_z`.

#### `macro.py`

**Objetivo:** describir el entorno económico sin dar órdenes de compra.

- `latest_known_series()` obtiene la última añada conocida de cada serie.
- `composite_z()` compara cada serie con su propia historia.
- `classify_regime()` resume crecimiento, inflación, crédito y valoración en un régimen, y
  calcula una inclinación hacia calidad de ±0,15 como máximo.

#### `sentiment.py`

**Objetivo:** detectar extremos de emoción, tanto del mercado como de cada activo.

- `market_mood()` mide el posicionamiento del mercado con lectura contraria: la euforia
  inclina a calidad y el miedo extremo, a valor.
- `asset_sentiment()` calcula por activo la narrativa, la atención y el cambio de tono
  corporativo.
- El mismo módulo activa dos vetos: shock negativo con mucha atención, con dos meses de
  espera, y euforia con subida previa de precio.

#### `textscore.py`

**Objetivo:** convertir titulares en la tabla `news`.

- `LexiconScorer` es una línea base sin dependencias, útil para validar el flujo pero no para
  decidir.
- `TransformerScorer` usa un clasificador de Hugging Face, por defecto FinBERT.
- `anonymise()` oculta la empresa antes de puntuar.
- `headlines_to_news()` elimina duplicados y agrega por ticker y día.

Las decisiones no llaman a este módulo: prepara datos para ellas.

#### `model.py`

**Objetivo:** ordenar acciones por retorno a 12 meses y demostrar si eso mejora al score.

- `add_labels()` crea la etiqueta. Una compañía dada de baja cuenta con su último valor.
- `training_set()` deja solo etiquetas ya realizadas en la fecha de ajuste. Es la purga que
  evita entrenar con el futuro.
- `walk_forward()` reentrena cada tres meses y produce predicciones fuera de muestra.
- `ic_table()` y `model_gate()` comparan modelo y score. El modelo pesa cero hasta tener 60
  meses de resultados y `t ≥ 2`.
- `newey_west_tstat()` corrige el solapamiento de las etiquetas.

#### `pipeline.py`

**Objetivo:** preparar en una sola pasada todo lo que necesitan la decisión y el backtest.

`prepare()` recorre los meses, crea el contexto de cada uno desde `asof(t)`, monta el panel de
variables con su etiqueta y lanza la validación walk-forward. Devuelve un objeto `Prepared`.

### Decisión y evaluación

#### `decision.py`

**Objetivo:** convertir las señales en órdenes concretas. Es el núcleo del proyecto.

- `STRATEGIES` define las seis carteras según las capas que activa cada una.
- `Portfolio` guarda las posiciones en unidades de retorno total, lo que incluye dividendos.
- `build_context()` reúne todo lo observable en un mes.
- `size_order()` calcula cuántas acciones enteras caben con comisión, impuesto y deslizamiento.
- `decide()` combina las señales, descuenta costes y aplica exclusiones, vetos, límites y
  umbral. Si ningún valor lo supera, compra la referencia. Avisa si no se alcanza el gasto
  mínimo o si la configuración del banco sigue sin confirmar.
- `apply_decision()` actualiza la cartera y el efectivo restante.

`decide()` no modifica la cartera ni depende de nada externo: con los mismos datos, la misma
decisión. Eso permite usarla igual en real y en las simulaciones.

#### `backtest.py`

**Objetivo:** comprobar qué capa aporta algo, con las mismas reglas que la compra real.

- `run_shadows()` simula mes a mes las seis carteras sombra.
- `evaluate()` calcula TIR, exceso, error de seguimiento, `t` y veredicto. Exige |t| ≥ 2,58 por
  las comparaciones múltiples.
- `layer_contribution()` mide lo que añade cada capa frente a fundamentales solos.
- `months_to_detect()` estima cuánto tardaría en confirmarse un exceso, si fuese real.
- `xirr_monthly()` calcula la rentabilidad ponderada por dinero.

#### `ledger.py`

**Objetivo:** evitar que puedas engañarte al revisar el pasado.

- `Ledger` guarda diario, propuesta y ejecución en un JSONL. Cada evento incluye el hash del
  anterior, y `verify()` detecta ediciones o borrados.
- Impone las reglas del ciclo: el diario va antes de la propuesta, y esta no se puede rehacer.
- `add_execution()` marca cuándo te has apartado de la propuesta, y `holdings()` reconstruye lo
  comprado.
- `snapshot_bundle()` guarda en Parquet lo que se sabía al decidir, con hash de cada tabla.
- `journal_scorecard()` compara tu intuición, la propuesta y la referencia a 12 meses.

### Salida e integración

#### `report.py`

**Objetivo:** presentar la decisión en un HTML autocontenido.

`render_report()` muestra la orden, los avisos, el contexto, los mejores candidatos, los vetos y
el texto del LLM. Si se le pasan, añade las carteras sombra y el aporte por capa. El contenido
se escapa, de modo que el texto del LLM no puede inyectar código en la página.

#### `llm.py`

**Objetivo:** añadir un abogado del diablo sin darle poder sobre la decisión.

- `build_dossier()` prepara un resumen solo con números del sistema, sin texto externo.
- `get_backend()` elige Anthropic, Ollama o ninguno.
- `devils_advocate()` devuelve un texto para el informe. Si el LLM falla, la decisión sigue
  adelante.

#### `realdata.py`

**Objetivo:** convertir datos gratuitos de Yahoo Finance y FRED en las tablas del contrato,
sin introducir información del futuro.

- `YahooClient` envuelve `yfinance` con pausas y reintentos. Cualquier objeto con los mismos
  tres métodos lo sustituye, que es como se prueba sin red.
- `read_universe_spec()` lee `universo.csv`, cuyas columnas opcionales corrigen lo que diga
  Yahoo.
- `fundamental_rows()` y `statement_rows()` traducen las partidas de Yahoo a los campos del
  contrato. También pasan a euros y ajustan las acciones por splits posteriores.
- `merge_fundamentals()` fija la fecha de publicación y acumula reexpresiones sin borrar nada.
- `fetch_macro()` descarga de FRED con añadas las series revisables, y el resto con un día de
  retraso.
- `update()` lo coordina todo. Un valor que falla no detiene a los demás. Escribe los Parquet,
  `calidad.csv` y un registro por descarga en `datos/descargas/`.

#### `sources.py`

**Objetivo:** traer datos públicos al formato del contrato.

- `fetch_fred()` descarga series de FRED, con todas sus añadas de ALFRED o con los valores
  actuales para series de mercado.
- `fetch_gdelt()` descarga tono y volumen de noticias por ticker, respetando su ritmo de
  llamadas.
- `parse_fred()` y `parse_gdelt_tone()` interpretan las respuestas por separado, para poder
  probarlas sin red.

#### `synthetic.py`

**Objetivo:** probar el sistema en un mercado donde se conoce la verdad.

`make_synthetic()` genera precios, cuentas, macro, noticias, altas y bajas. Con `signal=1`,
valor, calidad y extremos de sentimiento predicen retornos. Con `signal=0` no predicen nada, y
el sistema no debería encontrar ventaja.

#### `cli.py`

**Objetivo:** ofrecer el ciclo mensual como comandos.

| Comando | Qué hace |
|---|---|
| `demo` | Ejecuta todo con datos sintéticos y genera un informe |
| `actualizar` | Descarga datos de Yahoo y FRED, y muestra el informe de calidad |
| `diario` | Registra tu intuición antes de la propuesta |
| `proponer` | Valida los datos, decide, guarda la foto y escribe el informe |
| `ejecutar` | Registra la compra realizada |
| `verificar` | Comprueba la integridad del registro |

### Tests

| Fichero | Objetivo | Tests |
|---|---|---|
| `tests/conftest.py` | Crea los datos de prueba y una configuración rápida | — |
| `tests/test_point_in_time.py` | Alterar el futuro no cambia decisiones pasadas | 7 |
| `tests/test_decision.py` | Órdenes, costes, límites, umbral, compuerta y pureza de `decide()` | 16 |
| `tests/test_layers.py` | Capas de señal, estadística, contrato, fuentes, texto y configuración | 25 |
| `tests/test_flow.py` | Registro, LLM, informe, ciclo de comandos y placebo sin señal | 12 |
| `tests/test_realdata.py` | Divisas, splits, fechas de publicación, acumulación, calidad, FRED y ciclo con datos reales | 19 |
| `tests/fake_market.py` | Simula las respuestas de `yfinance` para probar sin red | — |

## Limitaciones

- El adaptador se ha probado con respuestas simuladas con el formato de `yfinance` 1.8. Las
  llamadas reales a Yahoo, FRED, GDELT y los LLM no se han ejecutado desde el entorno de
  desarrollo. La primera ejecución de `actualizar` es la prueba real: revisa su informe de
  calidad.
- Yahoo no tiene API oficial: puede limitar peticiones o cambiar formatos sin aviso. Si falla,
  sube `data.request_pause_s` o vuelve a intentarlo más tarde.
- Con cuatro ejercicios de Yahoo, el histórico útil para evaluar empieza en 2023.
- El impuesto sobre transacciones se aplica por país, sin mirar el umbral de capitalización.
  Es prudente, pero revisa los tipos cada año.
- No modela retenciones de dividendos, divisas, ventas ni la comisión de custodia.
- Black-Litterman, DuckDB y MLflow, previstos en el plan, no están incluidos. Con una compra
  al mes no hacen falta todavía.
