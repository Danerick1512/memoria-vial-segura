"""Demo de Memoria Vial Segura: portada, chat GraphRAG, mapa, boletín, dashboard, trazabilidad, SECI y acerca de.

Ejecutar:  streamlit run app/streamlit_app.py

Cada sección es una página (st.navigation): solo se ejecuta la que está abierta, así una pregunta en el
chat no vuelve a dibujar el mapa ni a consultar el dashboard.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parent))


def _secrets_a_entorno() -> None:
    """En Streamlit Cloud las credenciales llegan como secrets; config.py las lee del entorno."""
    try:
        for k, v in st.secrets.items():
            if isinstance(v, str):
                os.environ.setdefault(k, v)
    except Exception:  # sin secrets.toml (ejecución local con .env o variables del contenedor)
        pass


_secrets_a_entorno()
import config  # noqa: E402
from app import comun  # noqa: E402

st.set_page_config(page_title="Memoria Vial Segura", page_icon=str(APP / "recursos" / "icono.svg"),
                   layout="wide", initial_sidebar_state="expanded")
comun.registrar_tema_plotly()


def verificar_conexion() -> None:
    """Si Neo4j no responde, explica cómo configurarlo en vez de mostrar un traceback."""
    from grafo.conexion import driver

    try:
        driver()
    except Exception as e:  # noqa: BLE001
        driver.cache_clear()
        st.error(f"No se pudo conectar a Neo4j en `{config.NEO4J_URI}` ({type(e).__name__}).",
                 icon=":material/cloud_off:")
        if config.NEO4J_URI.startswith("bolt://localhost"):
            st.info("En local: `docker compose up -d` y revisa `.env`. En el servidor: "
                    "`docker compose -f docker-compose.prod.yml ps` y el archivo `.env` del VPS.")
        elif "databases.neo4j.io" in config.NEO4J_URI:
            st.info("Revisa que la instancia de AuraDB esté activa (console.neo4j.io → Resume) y que la clave sea correcta.")
        else:
            st.info("Revisa que el contenedor de Neo4j esté en marcha y que `NEO4J_PASSWORD` coincida.")
        st.stop()


PAGINAS = APP / "paginas"
inicio = st.Page(PAGINAS / "inicio.py", title="Inicio", icon=":material/home:", default=True)
navegacion = st.navigation({
    "": [inicio],
    "Consultar": [
        st.Page(PAGINAS / "chat.py", title="Chat con el agente", icon=":material/forum:", url_path="chat"),
        st.Page(PAGINAS / "mapa.py", title="Mapa de incidentes", icon=":material/map:", url_path="mapa"),
        st.Page(PAGINAS / "boletin.py", title="Boletín del turno", icon=":material/newspaper:", url_path="boletin"),
        st.Page(PAGINAS / "dashboard.py", title="Dashboard", icon=":material/monitoring:", url_path="dashboard"),
    ],
    "Conocimiento": [
        st.Page(PAGINAS / "trazabilidad.py", title="Trazabilidad", icon=":material/account_tree:", url_path="trazabilidad"),
        st.Page(PAGINAS / "seci.py", title="Modelo SECI", icon=":material/autorenew:", url_path="seci"),
        st.Page(PAGINAS / "acerca.py", title="Acerca del proyecto", icon=":material/info:", url_path="acerca"),
    ],
})

st.logo(str(APP / "recursos" / "logo.svg"), size="large", icon_image=str(APP / "recursos" / "icono.svg"))
with st.sidebar:
    comun.aviso_compacto()
comun.panel_admin()
verificar_conexion()
comun.precargar_embeddings()
navegacion.run()
