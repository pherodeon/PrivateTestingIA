# CLAUDE.md

Guía para trabajar en `Finance-model`. El detalle de uso y de cada módulo está en `README.md`.

## Qué es

Herramienta personal que responde una vez al mes a **¿qué compro con este importe?** Ordena un
universo cerrado de valores a 12 meses combinando fundamentales, macro, sentimiento y un modelo de
ranking, y propone órdenes con acciones enteras y costes reales. Registra cada decisión antes de
conocer su resultado, para medir qué capa aporta algo frente a comprar siempre un ETF global.

No predice el mercado, no propone ventas y no envía órdenes al bróker.

Paquete `inversion_mensual` (Python ≥ 3.12, `uv`), con dos entradas que comparten la lógica:
la consola `inversion-mensual` (`cli.py`) y una web local FastAPI + Jinja2 (`web.py`).

## Comandos

```powershell
# Tests y lint, en un entorno aparte (ver nota)
$env:UV_PROJECT_ENVIRONMENT = "$env:TEMP\inversion-mensual-dev"
uv run --locked --extra ml --extra dev pytest
uv run --locked --extra ml --extra dev pytest tests/test_decision.py -k benchmark
uv run --locked --extra ml --extra dev ruff check .

# Uso, en otra consola sin esa variable
uv run inversion-mensual demo          # Todo el ciclo con mercado sintético, sin red
uv run inversion-mensual web           # http://127.0.0.1:8765
```

- `desplegar.cmd` sincroniza `.venv` con `--extra ml`, **sin** `dev`: ahí no hay pytest ni ruff.
  El entorno aparte evita modificar el `.venv` que usa la web desplegada.
- La suite completa tarda casi tres minutos. Mientras editas, ejecuta solo los ficheros afectados;
  al terminar, todo.
- No ejecutes `ruff format`: el código no sigue ese formato y reescribiría casi todos los ficheros.
  Solo se usa `ruff check`, con líneas de hasta 100 caracteres.

## Arquitectura

```text
Yahoo/FRED ─ realdata, sources ─> datos/ ─> data.DataBundle ─ asof(t) ─┐
      fundamentals · macro · sentiment · model  <── pipeline.prepare ──┘
                              └─> decision.decide ─> ledger · report · backtest
Excel de ING ─ broker ─> movements ─> ledger ─> performance ─> web
```

| Pieza | Papel |
|---|---|
| `config.py` | Dataclasses congeladas cargadas de TOML. Una clave desconocida es un error |
| `data.py` | Contrato de las tablas de entrada y vista sin futuro `asof(t)` |
| `pipeline.py`, `model.py` | Contextos mensuales, LightGBM walk-forward y compuerta del modelo |
| `decision.py` | `decide()` es puro. Lo usan la decisión real y las seis carteras sombra (`STRATEGIES`) |
| `cli.propose_month` | Única vía para generar una propuesta, desde consola y desde web |
| `ledger.py` | Registro JSONL encadenado por hash: diario, propuestas y movimientos |
| `movements.py`, `performance.py` | Solo cálculo: posiciones FIFO y rentabilidad Dietz modificada |
| `web.py`, `access.py` | Interfaz, y clave y sesiones para la red local |

## Reglas que no se deben romper

1. **Sin mirar al futuro.** Al decidir, todo se lee a través de `bundle.asof(t)`. Un dato nuevo
   necesita su `available_date` real o una cota superior. Lo vigila `test_point_in_time.py`.
2. **El registro solo crece.** Nunca edites ni borres líneas de `registro/ledger.jsonl`; un
   movimiento se anula con otro evento. Cambiar la forma de los eventos o `_digest` puede romper
   la verificación de registros existentes.
3. **Orden del ciclo:** diario, propuesta, compra. Una propuesta no se rehace, y la web nunca la
   genera sola.
4. **El modelo pesa cero** hasta superar la compuerta (60 meses y t ≥ 2). No la relajes para que
   «funcione». Con señal 0 en el mercado sintético no debe aparecer ventaja.
5. **La macro solo inclina** el reparto valor/calidad (±0,15). La narrativa solo actúa como veto.
6. **El LLM solo opina** en el informe: recibe la decisión congelada y su texto no vuelve al sistema.
7. **Todo en euros.** La conversión de divisa se hace al importar, no en las capas.
8. **La web no contiene reglas de negocio** y por defecto escucha solo en `127.0.0.1`. Conserva
   las comprobaciones de host, origen y clave del middleware `guard`.
9. `[results.groups]` solo afecta a la pestaña Resultados, nunca a la propuesta.

## Datos privados

`registro/`, `datos/`, `informes/`, `logs/`, `config.toml`, `universo.csv`, `cartera.csv`,
`acceso.json` y los Excel del bróker son datos reales del usuario y no van a git.

- No los modifiques para probar: usa `tmp_path`, `make_synthetic` o `tests/fake_market.py`.
- `actualizar`, `diario`, `proponer`, `ejecutar` e `importar-ing` escriben en ellos. Ejecútalos solo
  si el usuario lo pide.
- Las claves (`FRED_API_KEY`, `ANTHROPIC_API_KEY`) se leen del entorno o de `.env`. No las muestres
  ni las subas.

## Convenciones

- Interfaz, documentación, docstrings y comentarios en español; identificadores en inglés, salvo
  los comandos y opciones de la consola y los nombres de dominio ya existentes.
- Los comentarios explican el porqué. Frases cortas y sin jerga en los textos de la web.
- Los tests no usan la red.
- Un parámetro nuevo va en `config.py` y, si el usuario lo ajusta, en `config.ejemplo.toml`. Si
  cambia el uso, actualiza también `README.md`.
- Plantillas sin framework ni paso de compilación: HTML, CSS y JS en `templates/`, con modo claro
  y oscuro.

## Evolución y estado

1. **Núcleo:** capas de señal, decisión, registro, carteras sombra y datos de Yahoo/FRED.
2. **Web local**, despliegue en Windows, acceso por red local e importación del Excel de ING.
3. **Resultados:** rentabilidad de la cartera frente al ETF y comparación a 12 meses de intuición,
   propuesta y compra real.
4. **Grupos de valores** configurables en Resultados. Sustituyen al filtro por compañía.

Límites conocidos: Yahoo solo da unos cuatro ejercicios de cuentas y casi ningún valor
dado de baja, así que el backtest es corto y optimista. No se modelan las retenciones de dividendos,
el riesgo de divisa ni la comisión de custodia.

El repositorio git empieza en la carpeta superior y contiene otros proyectos independientes, como
`ImageTools/`. Limita los cambios a `Finance-model/`.
