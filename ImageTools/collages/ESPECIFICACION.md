# Especificación — App web de collages

22 de noviembre de 2026 · Angel

## 1. Objetivo y alcance

La aplicación genera automáticamente páginas de collage a partir de una carpeta de fotos, permite editarlas y exporta cada página como imagen JPG o PNG. Se usa desde un navegador, en el PC o en cualquier dispositivo de la red local, móviles incluidos.

**Dentro de la v1**

- Cargar fotos desde una carpeta del equipo servidor o subiéndolas desde el navegador.
- Configurar la página: dimensiones, número de fotos por página, espaciado, margen exterior y color de fondo.
- Generar automáticamente los collages: fotos ordenadas por fecha de captura y colocadas en un mosaico adaptado a su orientación.
- Editar cada collage: intercambiar, sustituir, añadir y quitar fotos; cambiar la plantilla; reencuadrar; rotar; deshacer.
- Cambiar el número de fotos de páginas concretas e insertar páginas en medio.
- Guardar y retomar proyectos.
- Exportar en JPG o PNG, en descarga ZIP y en una carpeta del servidor.

**Fuera de la v1**

- Integración con Immich u otras fuentes externas.
- Autenticación y varios usuarios a la vez.
- Textos, títulos, marcos decorativos, esquinas redondeadas o fondos con imagen.
- Exportación a PDF multipágina.
- Despliegue en el NAS (la arquitectura lo debe permitir sin cambios de código).

## 2. Supuestos y restricciones

| Aspecto | Decisión v1 |
| --- | --- |
| Ejecución | En el PC del usuario (Windows, macOS o Linux). Después, posiblemente en un NAS mediante Docker |
| Acceso | Navegador en el mismo PC o en cualquier dispositivo de la LAN (`http://<ip-del-pc>:8000`) |
| Autenticación | Ninguna. Solo se escucha en la LAN y no se expone a Internet |
| Usuarios simultáneos | Uno. No hay control de concurrencia entre sesiones |
| Volumen | Hasta 2.000 fotos por proyecto |
| Formatos de entrada | JPEG, PNG, WebP y HEIC (los iPhone), este último mediante `pillow-heif` |
| Navegadores | Las dos últimas versiones de Chrome, Edge, Firefox y Safari (escritorio, iOS y Android) |
| Idioma de la interfaz | Español |

Las fotos originales nunca se modifican: la aplicación solo lee los originales y escribe en su propio directorio de datos y en la carpeta de salida.

## 3. Flujo de usuario

1. **Crear proyecto.** El usuario le pone nombre e indica el origen de las fotos: una ruta de carpeta del PC o una subida desde el navegador.
2. **Importar.** El servidor lee los EXIF (fecha y orientación), genera las miniaturas y muestra el progreso. Si alguna foto es ilegible, se avisa y se excluye.
3. **Configurar la página.** Dimensiones, fotos por página, espaciado, margen y color. Una vista previa de una página de ejemplo se actualiza en vivo.
4. **Generar.** Se crean todas las páginas y se muestran como cuadrícula de miniaturas.
5. **Revisar y editar.** El usuario abre una página y la edita: intercambiar, sustituir, reencuadrar, cambiar la plantilla o el número de fotos. También puede insertar páginas en medio. Todo se guarda automáticamente.
6. **Exportar.** El usuario elige el formato, la calidad y el destino. El servidor renderiza a resolución final y ofrece un ZIP para descargar y/o copia las imágenes a la carpeta de salida.
7. **Retomar.** El proyecto queda guardado y puede abrirse otro día para seguir editando o volver a exportar.

Si se cambia la configuración global después de editar, se avisa de que regenerar descarta las ediciones manuales. Ofrece dos opciones: regenerar solo las páginas no editadas, o todas.

## 4. Requisitos funcionales

### 4.1 Entrada de fotos

- **RF-01** Importar desde una ruta absoluta del PC, con opción de incluir subcarpetas (desactivada por defecto). La ruta se escribe en un campo de texto o se elige con un navegador de carpetas servido por la propia app.
- **RF-02** Subir fotos desde el navegador (selector múltiple y arrastrar y soltar). En el móvil se usa el selector de la galería. Las fotos subidas se copian al directorio del proyecto.
- **RF-03** Leer de cada foto: la fecha de captura (`DateTimeOriginal`; si no existe, la fecha de modificación del archivo, marcando la foto como «sin fecha EXIF»), la orientación EXIF, y el ancho y alto ya corregidos por esa orientación.
- **RF-04** Generar miniaturas de 400 px y vistas previas de 1.600 px por el lado mayor, en una caché por proyecto.
- **RF-05** Detectar duplicados exactos por hash y avisar, sin excluirlos automáticamente.
- **RF-06** Poder añadir fotos a un proyecto existente: van a la bandeja de no usadas.

### 4.2 Configuración de página

- **RF-10** Dimensiones en mm, cm, pulgadas o px. Con unidades físicas, se indica el DPI (por defecto 300).
- **RF-11** Formatos predefinidos: A4, A3, A5, carta, 10×15, 13×18, 15×20, 20×30, cuadrado 20×20 y 30×30. Cada uno en vertical u horizontal.
- **RF-12** Fotos por página: un entero N de 1 a 12, por defecto 6.
- **RF-13** Espaciado entre fotos y margen exterior, independientes, en la misma unidad que la página (por defecto 3 mm y 5 mm).
- **RF-14** Color de fondo con selector de color y entrada hexadecimal (por defecto blanco).
- **RF-15** Vista previa en vivo de la configuración con las primeras N fotos.

### 4.3 Generación

- **RF-20** Ordenar las fotos por fecha de captura ascendente (las empatadas, por nombre de archivo) y repartirlas en bloques consecutivos de N. La última página lleva el resto.
- **RF-21** Elegir la plantilla de cada página con el algoritmo de mosaico adaptativo (sección 5).
- **RF-22** Cada foto llena su celda con recorte centrado por defecto.
- **RF-23** Generar 2.000 fotos (unas 334 páginas con N = 6) en menos de 10 s, sin contar la importación. La generación solo calcula maquetas, no renderiza imágenes.

### 4.4 Edición de páginas

- **RF-30** Intercambiar dos fotos arrastrando una sobre otra, dentro de una página o entre páginas (desde el panel lateral de páginas).
- **RF-31** Sustituir una foto por otra de la bandeja de no usadas. La foto retirada vuelve a la bandeja.
- **RF-32** Quitar una foto de una página (pasa a la bandeja) o añadirla desde la bandeja. La plantilla se recalcula para el nuevo número de fotos.
- **RF-33** Cambiar el número de fotos de una página concreta (N local). Hay dos modos, a elegir en el momento:
    - **Desplazar**: las fotos sobrantes pasan a las páginas siguientes, o las que faltan se toman de ellas, manteniendo el orden cronológico. La reordenación se detiene en la primera página bloqueada.
    - **Solo esta página**: las sobrantes van a la bandeja y las que faltan se eligen de ella.
- **RF-34** Insertar una página vacía antes o después de cualquier página, con su propio N, para llenarla desde la bandeja o arrastrando fotos de otras páginas. También se pueden eliminar páginas (sus fotos van a la bandeja) y reordenarlas arrastrando.
- **RF-35** Ver las plantillas alternativas válidas para la página, ordenadas por puntuación, y aplicar una con un toque.
- **RF-36** Reencuadrar cada foto dentro de su celda: desplazamiento (arrastrar) y zoom de 100 % a 400 % (rueda o pellizco). No se puede dejar hueco dentro de la celda.
- **RF-37** Rotar una foto 90°, lo que cambia su orientación y puede cambiar la plantilla.
- **RF-38** Bloquear una página: ni las regeneraciones ni los desplazamientos de RF-33 la alteran. Una página editada manualmente queda marcada como «editada».
- **RF-39** Deshacer y rehacer (Ctrl+Z / Ctrl+Y y botones), con al menos 50 pasos por sesión.
- **RF-40** Bandeja de no usadas siempre accesible, con un contador y orden cronológico.

### 4.5 Exportación

- **RF-50** Formato JPG o PNG. Calidad JPG configurable de 60 a 100 (por defecto 92).
- **RF-51** Exportar todas las páginas, un rango (p. ej. «1-10, 15») o solo la página actual.
- **RF-52** Destino: descarga en ZIP, carpeta del servidor (por defecto `<proyecto>/export/`) o ambos.
- **RF-53** Nombres de archivo: `{proyecto}_{nº página con 3 dígitos}.{ext}`, p. ej. `verano2026_007.jpg`.
- **RF-54** Salida en sRGB sin EXIF. Con unidades físicas se escribe el DPI en los metadatos para que la impresión salga al tamaño correcto.
- **RF-55** La exportación corre en segundo plano, con barra de progreso y opción de cancelar.

### 4.6 Proyectos

- **RF-60** Lista de proyectos con nombre, número de fotos y páginas, fecha de modificación y miniatura de portada.
- **RF-61** Autoguardado tras cada cambio. Además se puede duplicar, renombrar y eliminar proyectos (eliminar no borra las fotos originales).
- **RF-62** Si una foto original desaparece de su ruta, se marca como «no encontrada» en la página y se bloquea la exportación de esa página hasta resolverlo.

## 5. Algoritmo de mosaico adaptativo

Cada página se maqueta con un árbol de cortes guillotina: la rejilla se deriva de las proporciones de sus fotos, de modo que el recorte medio se minimiza y no hay celdas fijas.

### 5.1 Representación

- Una maqueta es un árbol binario. Cada nodo interno es un corte **H** (hijos lado a lado) o **V** (uno encima del otro), y cada hoja es una foto.
- Si se ignoran espaciado y márgenes, la proporción natural (ancho/alto) de un nodo se calcula a partir de la de sus hijos, *a* y *b*:
    - corte H: *r* = *rₐ* + *r_b*
    - corte V: 1/*r* = 1/*rₐ* + 1/*r_b*
- Con esa proporción natural, cada foto cabe en su celda sin recorte. El único desajuste es entre la proporción natural del árbol y la del área útil de la página.
- El espaciado se incorpora restando a cada corte el hueco que añade y resolviendo las dimensiones de arriba abajo. Esto es exacto y se calcula en tiempo lineal.

### 5.2 Búsqueda

1. Generar candidatos para las N fotos de la página:
    - filas justificadas: todas las particiones de N en 1–4 filas, en orden;
    - columnas justificadas: lo mismo por columnas;
    - árboles guillotina aleatorios: unos 200, con N ≤ 12.
2. Para cada candidato, ajustar el árbol al área útil: escalar y repartir el desajuste de proporción entre los cortes, lo que introduce recorte.
3. Puntuar y quedarse con el mejor. Guardar los 5 siguientes como alternativas (RF-35).
4. Mejora local: intercambiar pares de fotos dentro de la página y rotar cortes H↔V mientras la puntuación mejore.

### 5.3 Puntuación (menor es mejor)

```
S = w1 · C̄ + w2 · max(0, Amax/Amin − k) + w3 · D
```

- C̄ = fracción media de cada foto que queda fuera de su celda (recorte).
- Amax/Amin = cociente entre la celda más grande y la más pequeña, penalizado a partir de k = 3, para que ninguna foto quede diminuta.
- D = desorden cronológico: número de pares cuyo orden de lectura (izquierda a derecha, arriba abajo) contradice el orden por fecha. Con el ajuste «respetar orden de lectura» (desactivado por defecto) los intercambios de 5.2.4 se prohíben.
- Pesos iniciales: w₁ = 1, w₂ = 0,3, w₃ = 0,05, configurables en un archivo de ajustes avanzados.

### 5.4 Reglas adicionales

- Ninguna celda puede bajar de un mínimo: por defecto el 8 % del lado menor de la página.
- La plantilla es determinista para un mismo conjunto de fotos y configuración (semilla fija), para que regenerar dé el mismo resultado.
- El reencuadre manual (RF-36) se guarda por celda como desplazamiento y zoom normalizados, así que sobrevive a cambios de tamaño de página.
- Objetivo de rendimiento: menos de 30 ms por página con N = 12.

## 6. Requisitos no funcionales

| Id | Requisito | Objetivo |
| --- | --- | --- |
| RNF-01 | Importación de 2.000 fotos de 12 MP (EXIF + miniaturas) | < 3 min en un PC de 4 núcleos, en paralelo |
| RNF-02 | Respuesta de la edición (intercambio, reencuadre) | < 100 ms percibidos; el render se hace en el cliente |
| RNF-03 | Exportación de una página A4 a 300 DPI (2480×3508 px) | < 1,5 s por página |
| RNF-04 | Fidelidad | La exportación coincide con la vista previa, sin diferencias de posición mayores de 1 px a la resolución de salida |
| RNF-05 | Memoria del servidor | < 1,5 GB durante la exportación, procesando una página a la vez por worker |
| RNF-06 | Robustez | Los proyectos se escriben de forma atómica (archivo temporal + renombrado). Un cierre inesperado no corrompe el proyecto |
| RNF-07 | Usabilidad móvil | Interfaz usable desde 360 px de ancho; objetivos táctiles de al menos 44 px |
| RNF-08 | Portabilidad | Arranque con un comando (`collage serve`) o con `docker compose up`, sin cambios de código entre PC y NAS |
| RNF-09 | Seguridad básica | El navegador de carpetas solo muestra rutas bajo una lista de raíces permitidas, configurable |

## 7. Arquitectura y stack

La aplicación es un único proceso Python: sirve el frontend compilado, la API y los trabajos en segundo plano, sin Redis, colas externas ni base de datos. Así se arranca igual en el PC que en un contenedor en el NAS.

```
   Navegador del PC          Móvil o tablet en la LAN
          │                           │
          └──────── HTTP · JSON + SSE ┘
                        │
 ┌──────────── Servidor Python · FastAPI · puerto 8000 ────────────┐
 │                                                                  │
 │  Motor de mosaico  ◄──  API FastAPI  ──►  Trabajos en 2.º plano  │
 │  árboles guillotina     REST + SSE        importar: EXIF, miniat.│
 │  puntuación + alt.      sirve frontend    exportar: render Pillow│
 └──────────────────────────────────────────────────────────────────┘
          │ lee y escribe          │ exporta           ▲ lee
          ▼                        ▼                   │
    data/projects           Carpeta de salida    Fotos originales
    project.json, caché     JPG o PNG            solo lectura
```

El navegador solo habla con la API. Los trabajos leen los originales y escriben la caché y la salida; el motor de mosaico es una librería pura sin E/S, fácil de probar.

| Capa | Elección | Motivo |
| --- | --- | --- |
| Servidor | Python 3.12, FastAPI, Uvicorn escuchando en `0.0.0.0:8000` | Tipado con Pydantic, OpenAPI automático, SSE nativo |
| Imágenes | Pillow + `pillow-heif`; `pyvips` opcional para exportaciones grandes | Pillow cubre todo; pyvips reduce memoria y tiempo si hace falta |
| Trabajos | `ProcessPoolExecutor` dentro del proceso, con cola y cancelación propias | Paraleliza importar y exportar sin infraestructura extra |
| Motor de mosaico | Módulo `collage.layout` en Python puro (NumPy opcional) | Determinista y testeable por separado |
| Frontend | SvelteKit con `adapter-static` + TypeScript | Ligero; compila a archivos estáticos que sirve FastAPI |
| Arrastrar y soltar | Pointer Events con una librería como SortableJS; pellizco y zoom propios | Un mismo código para ratón y táctil |
| Configuración | `settings.toml`: puerto, directorio de datos, raíces permitidas | Igual en PC y Docker (montando volúmenes) |
| Empaquetado | `pipx install` con comando `collage serve`; `Dockerfile` + `docker-compose.yml` | Cumple RNF-08 |
| Pruebas | `pytest` (motor, API, render) y Playwright (flujos en escritorio y móvil emulado) | Cubre los criterios de la sección 11 |

## 8. Modelo de datos y persistencia

Cada proyecto es una carpeta con un `project.json` como fuente de verdad. No hay base de datos: con un solo usuario y 2.000 fotos, un JSON de unos 2 MB basta y es fácil de respaldar.

```
data/
  projects/
    <project_id>/
      project.json          # fuente de verdad
      project.json.bak      # copia previa al último guardado
      uploads/              # fotos subidas desde el navegador
      cache/thumb/<hash>.webp
      cache/preview/<hash>.webp
      export/               # salida por defecto
```

### Entidades

| Entidad | Campos principales |
| --- | --- |
| Project | `id`, `name`, `created_at`, `updated_at`, `source` (`folder` + ruta + recursivo, o `upload`), `settings`, `photos[]`, `pages[]`, `tray[]`, `schema_version` |
| Settings | `page_w`, `page_h`, `unit` (mm/cm/in/px), `dpi`, `n_per_page`, `spacing`, `margin`, `bg_color`, `respect_reading_order`, `export` (formato, calidad, destino, carpeta) |
| Photo | `id` (hash SHA-1 del contenido), `path`, `filename`, `taken_at`, `taken_at_source` (exif/mtime), `width`, `height` (ya orientados), `rotation_user` (0/90/180/270), `status` (ok/missing/error) |
| Page | `id`, `index`, `n` (N local), `layout` (árbol guillotina), `cells[]`, `locked`, `edited`, `alternatives[]` |
| Cell | `photo_id`, `rect` (x, y, w, h normalizados 0–1 en la página), `crop` (cx, cy, zoom: centro y zoom normalizados) |

La bandeja (`tray[]`) es una lista ordenada de `photo_id` no asignados. Cada foto está en exactamente un sitio: en una celda o en la bandeja.

Todas las coordenadas se guardan normalizadas. Los píxeles solo se calculan al renderizar, a partir de `page_w`, `page_h`, `unit` y `dpi`.

El historial de deshacer vive en el cliente, como lista de operaciones inversas. No se persiste entre sesiones.

## 9. API REST

La API es JSON sobre HTTP, con prefijo `/api`. Los trabajos largos (importar, exportar) devuelven un `job_id`, y su progreso se consulta por Server-Sent Events. OpenAPI se autogenera en `/docs`.

| Método | Ruta | Uso |
| --- | --- | --- |
| GET | `/api/projects` | Listar proyectos |
| POST | `/api/projects` | Crear proyecto (`name`, `source`, `settings`) |
| GET | `/api/projects/{id}` | Proyecto completo |
| PATCH | `/api/projects/{id}` | Renombrar o cambiar `settings` |
| DELETE | `/api/projects/{id}` | Eliminar proyecto (no toca los originales) |
| POST | `/api/projects/{id}/duplicate` | Duplicar |
| GET | `/api/fs/browse?path=` | Navegar carpetas dentro de las raíces permitidas |
| POST | `/api/projects/{id}/import` | Importar desde la carpeta → `job_id` |
| POST | `/api/projects/{id}/upload` | Subida multipart de fotos, en lotes |
| GET | `/api/photos/{project}/{photo}/thumb` · `/preview` | Imágenes cacheadas, con `Cache-Control` inmutable |
| POST | `/api/projects/{id}/generate` | Generar páginas (`scope`: all ó unedited) |
| POST | `/api/projects/{id}/ops` | Aplicar una lista de operaciones de edición (abajo) y devolver el estado resultante de las páginas afectadas |
| POST | `/api/projects/{id}/pages/{page}/alternatives` | Calcular plantillas alternativas |
| POST | `/api/projects/{id}/export` | Exportar (`pages`, `format`, `quality`, `dest`) → `job_id` |
| GET | `/api/jobs/{job}/events` | Progreso por SSE |
| DELETE | `/api/jobs/{job}` | Cancelar trabajo |
| GET | `/api/jobs/{job}/download` | Descargar el ZIP |

**Operaciones de edición** (cuerpo de `/ops`, se aplican atómicamente): `swap`, `replace_from_tray`, `remove_to_tray`, `add_from_tray`, `set_page_n` (con `mode`: shift o local), `insert_page`, `delete_page`, `move_page`, `set_layout`, `set_crop`, `rotate_photo` y `lock_page`. Cada operación lleva el `rev` del proyecto; si no coincide, la respuesta es 409 y el cliente recarga.

## 10. Interfaz

La interfaz tiene cinco pantallas. En escritorio usa paneles laterales; en móvil, pestañas inferiores y hojas deslizantes.

| Pantalla | Contenido | Móvil |
| --- | --- | --- |
| Proyectos | Tarjetas con portada, nombre, fotos/páginas y fecha; botón «Nuevo» | Lista vertical |
| Nuevo / importar | Nombre, origen (ruta con navegador de carpetas o subida), progreso de importación y avisos de fotos sin EXIF, duplicadas o ilegibles | Subida desde la galería |
| Configuración | Formulario de página a la izquierda y vista previa en vivo a la derecha; botón «Generar» | Formulario arriba, vista previa plegable |
| Vista general | Cuadrícula de páginas con número, N, marca de editada o bloqueada; arrastrar para reordenar; insertar entre páginas con un «+» | 2 columnas |
| Editor de página | Lienzo central; tira de páginas a un lado; bandeja de no usadas abajo; barra con N local, plantillas alternativas, bloquear, deshacer y rehacer | Lienzo a pantalla completa; bandeja y páginas en hojas deslizantes |

**Gestos y atajos del editor**

- Arrastrar foto sobre foto: intercambiar. Arrastrar desde la bandeja sobre una foto: sustituir. Arrastrar a la bandeja: quitar.
- En el móvil, el arrastre de una foto empieza con una pulsación larga (300 ms), para no confundirlo con el desplazamiento de la página.
- Doble clic o doble toque en una foto: entra en modo reencuadre (arrastrar desplaza, rueda o pellizco hace zoom). Salir con Esc o tocando fuera.
- Menú contextual (clic derecho o pulsación larga sin mover): rotar, quitar, enviar a otra página, ver original.
- Atajos: Ctrl+Z / Ctrl+Y, ← / → para cambiar de página, L para bloquear.
- La vista previa se dibuja en el navegador (canvas o CSS) con imágenes de 1.600 px. La exportación final la renderiza el servidor desde los originales.

## 11. Criterios de aceptación

- [ ] Con 23 fotos y N = 6 se generan 4 páginas (6, 6, 6, 5) en orden cronológico.
- [ ] Las fotos sin EXIF se ordenan por fecha de modificación y aparecen señaladas en la importación.
- [ ] Una página con 3 verticales y 3 horizontales obtiene una plantilla con un recorte medio inferior al 15 %.
- [ ] Cambiar la página 2 a N = 8 en modo «desplazar» mueve 2 fotos desde la página 3, y el orden global se mantiene; las páginas bloqueadas no cambian.
- [ ] Insertar una página vacía entre la 3 y la 4 la renumera como 4 y permite llenarla desde la bandeja.
- [ ] Intercambiar fotos entre las páginas 1 y 5 desde el móvil funciona con pulsación larga y arrastre.
- [ ] Ninguna foto puede estar en dos sitios a la vez, y la suma de fotos en las páginas más las de la bandeja es igual al total importado.
- [ ] Un reencuadre con zoom de 200 % se ve igual en la vista previa y en el JPG exportado (diferencia ≤ 1 px).
- [ ] Exportar en A4 a 300 DPI produce archivos de 2480×3508 px con 300 DPI en los metadatos y nombres `proyecto_001.jpg`, `proyecto_002.jpg`…
- [ ] Cerrar el servidor en mitad de una edición y reabrirlo conserva el último estado guardado.
- [ ] Importar 2.000 fotos y generar las páginas cumple RNF-01 y RF-23.
- [ ] La app es accesible desde un móvil de la LAN en `http://<ip-del-pc>:8000` sin configuración extra.

## 12. Después de la v1

- Despliegue en el NAS con Docker.
- Importar álbumes de Immich como origen de fotos.
- Textos y títulos por página, esquinas redondeadas, bordes y fondos con imagen.
- Exportación a PDF multipágina para imprenta, con sangrado y marcas de corte.
- Detección de caras para centrar el recorte automático en las personas.
- Agrupar páginas por evento (saltos de fecha grandes) en lugar de bloques fijos de N.

---

## Anexo — Notas de implementación (v1.0.1)

Diferencias y concreciones del código entregado respecto al texto acordado:

| Punto | Especificación | Implementación |
| --- | --- | --- |
| Frontend (sección 7) | SvelteKit + TypeScript | HTML, CSS y JavaScript sin dependencias ni compilación; basta con `pip install`. Misma API y comportamiento |
| Deshacer (sección 8) | Lista de operaciones inversas en el cliente | Instantáneas del estado de páginas y bandeja en el cliente (50 pasos), restauradas con la operación `restore_state` |
| Operaciones (sección 9) | Lista de 12 operaciones | Además: `move_photo` (enviar una foto a otra página sin intercambio) y `restore_state` (deshacer/rehacer) |
| Página (sección 8) | `layout`, `cells[]`, `alternatives[]` | Se persisten el árbol (`tree`) y los reencuadres (`crops`); las celdas se calculan al servir y las alternativas bajo demanda |
| Exportación (RF-62) | Bloquear páginas con fotos no encontradas | Ampliado: cualquier página que no se pueda renderizar (foto no encontrada, ilegible o corrupta, página vacía o error de proceso) se omite con su motivo y el resto de páginas se exporta. El resultado lista las páginas omitidas |
| Reencuadre (RNF-04) | — | La región de recorte se limita siempre a los bordes de la foto (corrige el error «box offset can't be negative» por redondeo en coma flotante) |
| Dimensiones (RF-03) | Ancho y alto corregidos por orientación EXIF | Se verifican contra la imagen ya orientada (protege frente a HEIC con etiqueta de orientación incoherente); el render usa siempre el tamaño real de la imagen |
