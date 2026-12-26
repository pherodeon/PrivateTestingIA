FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    COLLAGE_DATA_DIR=/data COLLAGE_ALLOWED_ROOTS=/photos:/export

WORKDIR /app
COPY pyproject.toml README.md ./
COPY collage ./collage
RUN pip install --no-cache-dir .

EXPOSE 8000
VOLUME ["/data"]
CMD ["collage", "serve", "--host", "0.0.0.0", "--port", "8000"]
