
<h1 align="center">
  <img src="doc\project-logo.png" width="250" alt="DailyPlanet" style="background:white; padding:4px" width="250">
</h1>


# Objetivos del proyecto
Descargar noticias de fuentes de internet a una carpeta sincronizada en Sharepoint.  
Leer noticias “raw” (por ejemplo JSONL/Parquet) desde una carpeta sincronizada con SharePoint.  
Cargarlas en PostgreSQL.  
Generar embeddings.  
Guardar embeddings de forma vectorial (pgvector).  

# Estructura del proyecto
DailyPlanet/
    config.py
    db.py → conexión y tabla.
    embeddings.py → llamadas a API.
    ingest.py → pipeline ETL.
    requirements.txt

# Por que se necesita la BBDD:
Los ficheros raw NO sirven como sistema de consulta ni como sistema de persistencia de vectores.
Necesitas una base de datos porque:
1. Los ficheros raw no permiten búsquedas eficientes
2. No pueden almacenar embeddings indexados
3. No permiten consultas vectoriales (similaridad)
4. No garantizan consistencia, integridad ni actualizaciones seguras
5. No escalan cuando tienes miles o decenas de miles de documentos
6. No permiten trabajo colaborativo ordenado


## Las búsquedas sobre ficheros raw son extremadamente lentas
Si tienes 10.000 noticias y quieres buscar:

“Todas las noticias que hablen de precios regulados del gas desde 2024”

Con ficheros tienes que:

Cargar miles de archivos en memoria,
Leerlos uno por uno,
Buscar coincidencias,
Filtrar manualmente.

⚠️ Esto puede tardar minutos u horas.

## No puedes guardar los embeddings en ficheros raw de forma eficiente
Un embedding típico tiene 768–4096 dimensiones → una lista gigante de números flotantes.
Guardar embeddings en ficheros tiene varios problemas:

No hay indexación → búsqueda lenta.
No hay consistencia: ¿qué pasa si reescribes un fichero?
No hay “relación” clara entre texto y embedding.
Si un fichero se corrompe, pierdes datos.

Con pgvector:
```SQL
ALTER TABLE articles ADD COLUMN embedding vector(1536);
```

## No puedes hacer RAG con ficheros raw
El corazón de un RAG es:
consulta → embedding de la consulta → búsqueda vectorial → recuperar fragmentos → inferencia

```SQL
SELECT id, title, raw_text
FROM articles
ORDER BY embedding <-> :query_embedding
LIMIT 5;
```
Esto es matemáticamente imposible de hacer eficientemente con ficheros raw, porque:

 - Tendrías que cargar todos los vectores a memoria.
 - Comparar uno por uno.
 - Ordenar por distancia euclidiana.
 - Todo en Python, lento y sin indexación.

Con pgvector:

Indexación HNSW.
Búsqueda semántica instantánea.
RAG fluido.

## No puedes trabajar colaborativamente con ficheros raw
Si dos personas:

Añaden noticias,
Calculan embeddings,
Modifican datos,

todos pisan los cambios de los demás.
No existe:

Control de concurrencia
Transacciones
Locks
Consistencia ACID

Con una base de datos:

Cada usuario hace consultas sin romper nada.
Se pueden añadir nuevos lotes de noticias.
Se evitan duplicados (PRIMARY KEY).
Se mantiene un registro de todo.

## Conclusiones

Los ficheros raw son necesarios para almacenar el texto original, reproducible y auditable.
Pero no sirven como motor de búsqueda, ni para embeddings, ni para RAG.
Necesitas una base de datos para:

Consultar rápido
Guardar embeddings
Procesar millones de vectores
Evitar duplicados y conflictos
Trabajar en equipo


Incluso para un proyecto pequeño es obligatorio usar un motor:

PostgreSQL + pgvector
Qdrant
Chroma
Milvus Lite


# Opciones para BBDD

## OPCIÓN 1 — PostgreSQL + pgvector (RECOMENDADA)
La mejor si quieres montar algo serio, escalable y robusto.
🔧 ¿Qué necesitas?
Instalación:

PostgreSQL 15 o 16 para Windows (instalador oficial: EnterpriseDB)
Añadir la extensión:
CREATE EXTENSION vector;


Un directorio NO sincronizado con OneDrive:
C:\databases\postgres_data\


Un cliente SQL:

pgAdmin
DBeaver (muy recomendado)


Python con librerías:

psycopg2
sqlalchemy
pgvector
pandas



✔ Ventajas:

Muy robusto.
Escala a millones de embeddings.
Soporte directo de pgvector.
Permite consultas híbridas (SQL + vector).
Ideal para RAG serio y analítica avanzada.

✖ Inconvenientes:

Configuración inicial más compleja.
No se puede sincronizar con OneDrive → el equipo debe tener una máquina “maestra” o trabajar todos con copia de solo lectura (pero esto es normal en sistemas locales).


✔ A) PostgreSQL + pgvector (opción recomendada)

PostgreSQL
pgAdmin o DBeaver
Extensión pgvector

```
pip install psycopg2 sqlalchemy pgvector pandas requests
```

## OPCIÓN 2 — Qdrant Local (muy sencillo, potente y moderno)
Un motor vectorial puro, muy ligero y extremadamente rápido.
🔧 ¿Qué necesitas?

Instalar Qdrant con Docker:
docker run -p 6333:6333 qdrant/qdrant

o versión standalone sin Docker (descarga directa para Windows).
Python:

qdrant-client
numpy
pydantic



✔ Ventajas:

Rendimiento brutal.
Simplicísimo de usar desde Python.
Admite millones de vectores sin problemas.
No necesitas SQL.

✖ Inconvenientes:

No guarda textos estructurados tipo SQL (sí guarda payloads JSON).
No es un motor relacional completo.


## OPCIÓN 3 — ChromaDB (local, casi sin instalación)
Extremadamente fácil para empezar, muy útil para prototipos rápidos.
🔧 ¿Qué necesitas?
Solo instalas:
pip install chromadb

✔ Ventajas:

Rápido de usar.
Local, compatible con Windows.
Perfecto para RAG simple.

✖ Inconvenientes:

No es tan robusto como PostgreSQL.
Menos adecuado para datasets muy grandes.

## OPCIÓN 4 — SQLite + VecDB (ej. SQLite + LanceDB, SQLite con extensiones)
Buena mezcla de simplicidad + robustez sin instalar un servidor.
✔ Ventajas:

Muy simple, un único fichero.
Muy rápido para prototipos.

✖ Inconvenientes:

No escalable para millones de vectores.
Menos seguro ante corrupción si se sincroniza accidentalmente.

## Opcion 5 . OPCIÓN 5 — Milvus Lite (local, alta capacidad)
✔ Ventajas:

Tecnología de producción muy potente.
Alto rendimiento.

✖ Inconvenientes:

Más complejo de configurar.
Requiere recursos.




## Buenas prácticas incorporadas en el ejemplo

Idempotencia ligera:

Se usa ON CONFLICT (id) DO NOTHING: si vuelves a procesar un fichero, no duplicas noticias.

Embeddings en lote:

generate_and_store_embeddings(batch_size=64) recorre solo artículos sin embedding.


Separación de responsabilidades:

db.py → conexión y tabla.
embeddings.py → llamadas a API.
ingest.py → pipeline ETL.


## Siguiente paso sugerido
Si me dices:

Qué proveedor concreto de embeddings quieres usar (OpenAI, Azure OpenAI, otro),
Y si la BD va a estar en local o Azure Database for PostgreSQL,

te puedo ajustar el código:

Con el endpoint y cabeceras exactas para Azure OpenAI.
Con un ejemplo de consulta completa RAG:

generación de embedding de la pregunta,
llamada a PostgreSQL,
construcción del contexto para LLM.



¿Con qué proveedor de embeddings tienes pensado trabajar: OpenAI “clásico”, Azure OpenAI o algún otro?





# Estructura tablas BBDD
```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

```sql
CREATE TABLE IF NOT EXISTS articles (
    id              UUID PRIMARY KEY,
    source_url      TEXT,
    title           TEXT,
    raw_text        TEXT,
    published_at    TIMESTAMPTZ,
    embedding       vector(1536)  -- por ej. dimensión 1536
);
```


