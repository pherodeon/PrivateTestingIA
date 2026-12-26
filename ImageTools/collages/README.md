# Collage

La especificación funcional completa está en [`ESPECIFICACION.md`](ESPECIFICACION.md).

Aplicación web para crear collages de fotos. Repartes una carpeta de fotos en páginas con un mosaico que se adapta a la orientación de cada foto, editas cada página y exportas JPG o PNG listos para imprimir. Funciona en cualquier sistema operativo y desde el móvil, a través de la red local.

## Puesta en marcha

Requiere Python 3.11 o posterior.

```bash
cd ImageTools/collages
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -e .
collage serve            # o: python -m collage serve
```

Al arrancar, la consola muestra dos direcciones:

```
Collage en marcha:  http://localhost:8000   ·   LAN: http://192.168.1.50:8000
```

Desde el móvil, abre la dirección LAN. El cortafuegos del PC debe permitir el puerto 8000 en la red privada.

Opciones de `collage serve`: `--port 8080`, `--host 127.0.0.1` (solo este equipo), `--data-dir RUTA` y `--config settings.toml`.

### Configuración (`settings.toml`)

| Clave | Por defecto | Uso |
| --- | --- | --- |
| `server.port` | 8000 | Puerto |
| `storage.data_dir` | `~/.collage` | Proyectos, miniaturas y exportaciones |
| `storage.allowed_roots` | `["~"]` | Carpetas que se pueden explorar, importar y usar como destino |
| `layout.w1/w2/w3/k` | 1 / 0,3 / 0,05 / 3 | Pesos del algoritmo de mosaico |

Las variables de entorno `COLLAGE_DATA_DIR`, `COLLAGE_ALLOWED_ROOTS` (separadas por `:` o `;` en Windows) y `COLLAGE_PORT` tienen prioridad sobre el archivo.

### Docker (por ejemplo, en un NAS)

Edita la ruta de las fotos en `docker-compose.yml` y ejecuta:

```bash
docker compose up -d
```

## Uso

1. **Nuevo proyecto.** Indica una carpeta del equipo (con un explorador integrado) o sube fotos desde el navegador. Se leen las fechas EXIF y se generan miniaturas. La app avisa de fotos sin fecha, duplicadas o ilegibles.
2. **Configuración.** Formato (A4, 10×15…) o medidas libres en mm/cm/in/px, resolución, fotos por página, espaciado, margen y color de fondo. La vista previa se actualiza en vivo.
3. **Generar.** Las fotos se ordenan por fecha de captura y se reparten en bloques de N.
4. **Editar** (los cambios se guardan solos):

| Acción | Ratón | Táctil |
| --- | --- | --- |
| Intercambiar fotos | Arrastrar una sobre otra | Pulsación larga y arrastrar |
| Intercambiar entre páginas | Arrastrar sobre una miniatura de la tira lateral; se abre esa página y sueltas sobre la foto | Igual, con la tira en «Páginas» |
| Quitar a la bandeja | Arrastrar a la bandeja o tecla Supr | Arrastrar a la bandeja |
| Sustituir desde la bandeja | Arrastrar de la bandeja sobre una foto | Igual |
| Añadir desde la bandeja | Arrastrar a una zona libre de la página o doble clic en la bandeja | Igual |
| Reencuadrar | Doble clic; arrastrar y rueda para zoom; Intro o Esc para terminar | Doble toque; arrastrar y pellizcar |
| Rotar, enviar a otra página, ver original | Clic derecho | Pulsación larga sin mover |
| Nº de fotos de la página | Campo «Fotos»: desplazar a las páginas siguientes o solo esta página | Igual |
| Plantillas alternativas | Botón «Plantillas» | Igual |
| Bloquear página | Botón o tecla L | Botón |
| Deshacer / rehacer | Ctrl+Z / Ctrl+Y | Botones |
| Cambiar de página | ← / → | Flechas de la barra |

En la vista general puedes reordenar páginas arrastrándolas, insertar páginas vacías antes o después de cualquiera, y bloquearlas o eliminarlas.

5. **Exportar.** JPG (calidad 60–100) o PNG, todas las páginas o un rango (`1-10, 15`), como ZIP para descargar y/o en una carpeta del equipo. Las imágenes salen en sRGB, sin EXIF y con los ppp en los metadatos. Los archivos se llaman `proyecto_001.jpg`, `proyecto_002.jpg`…

   Si una página no se puede renderizar (foto no encontrada, ilegible o corrupta, página vacía), se omite y el resto se exporta igualmente. Al terminar, el diálogo lista las páginas omitidas y el motivo de cada una.

## Arquitectura

```
collage/
  api.py        FastAPI: REST + SSE; sirve la interfaz
  engine.py     reparto en páginas, maquetación y operaciones de edición
  layout.py     motor de mosaico (árboles de cortes guillotina)
  imaging.py    EXIF, miniaturas, render final (Pillow + pillow-heif)
  jobs.py       importación/exportación en procesos paralelos, con progreso y cancelación
  storage.py    proyectos en project.json con escritura atómica y copia .bak
  static/       interfaz web (HTML + CSS + JS, sin compilación)
tests/          pytest: motor, operaciones, API, fidelidad del render
```

Cada proyecto vive en `~/.collage/projects/<id>/` (`project.json`, `cache/`, `uploads/`, `export/`). Las fotos originales nunca se modifican. La documentación OpenAPI está en `/docs`.

### Diferencias con la especificación

La interfaz está hecha en JavaScript sin dependencias en vez de SvelteKit. Así no hace falta Node ni un paso de compilación, y basta con `pip install`. El resto de diferencias y concreciones está en el anexo de `ESPECIFICACION.md`.

### Cambios en 1.0.1

- Corregido el error `ValueError: box offset can't be negative` al exportar. Por redondeo en coma flotante, la región de recorte podía empezar en -0,0000000000001 px cuando una foto encajaba justo en su celda. Ahora se limita siempre a los bordes de la foto.
- Cada página se exporta de forma aislada: si una falla, se omite con su motivo y las demás continúan. Si un proceso de render se cae, se recrea automáticamente.
- Las dimensiones de cada foto se verifican contra la imagen ya orientada (HEIC con orientación EXIF incoherente).

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Cubren, entre otros, los criterios de aceptación de reparto (23 fotos → 6/6/6/5), «desplazar» con páginas bloqueadas, inserción de páginas, el invariante de fotos, el recorte inferior al 15 % con 3 verticales + 3 horizontales, la generación de 2.000 fotos en menos de 10 s, la exportación A4 a 2480×3508 px y 300 ppp, las fotos no encontradas y la fidelidad del reencuadre entre vista previa y render.
