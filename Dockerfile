# Imagen de la app Memoria Vial Segura (Streamlit + agente GraphRAG). Neo4j corre en su propio contenedor.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf \
    TZ=America/Lima

WORKDIR /app

# Dependencias primero (capa cacheada mientras requirements.txt no cambie). torch en versión CPU.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Modelo de embeddings dentro de la imagen: el contenedor arranca sin descargar nada.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"
ENV HF_HUB_OFFLINE=1

COPY . .

RUN useradd --create-home --uid 10001 app \
    && chown -R app:app /app /opt/hf
USER app

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)"

CMD ["streamlit", "run", "app/streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501"]
