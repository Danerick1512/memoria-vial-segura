"""Piezas compartidas por las páginas de la demo: datos cacheados, estilo, trazabilidad y modo administrador."""
from __future__ import annotations

import hmac
import json
import re
import threading

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

import config
from agente import consultas
from agente.sintesis import RE_CITA_DOC

# Paleta (dataviz): rampa azul secuencial y slots categóricos 1-2
AZUL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SERIE_1, SERIE_2 = "#2a78d6", "#eb6834"
TINTA, TINTA_SUAVE, REJILLA = "#1c2533", "#5b6577", "#e6ebf2"


def registrar_tema_plotly() -> None:
    """Un solo estilo para todos los gráficos: tipografía, rejilla suave y colores de la paleta."""
    if "memoria_vial" in pio.templates:
        return
    pio.templates["memoria_vial"] = go.layout.Template(layout=dict(
        font=dict(family="Inter, Segoe UI, sans-serif", size=13, color=TINTA),
        title=dict(font=dict(size=15, color=TINTA), x=0, xanchor="left"),
        colorway=[SERIE_1, SERIE_2, "#1f9e89", "#8a5cf6", "#d9a400", "#c2410c"],
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor=REJILLA, linecolor=REJILLA, zeroline=False, title=dict(font=dict(color=TINTA_SUAVE))),
        yaxis=dict(gridcolor=REJILLA, linecolor=REJILLA, zeroline=False, title=dict(font=dict(color=TINTA_SUAVE))),
        hoverlabel=dict(font=dict(family="Inter, Segoe UI, sans-serif")),
        margin=dict(t=48, b=8, l=8, r=8),
    ))
    pio.templates.default = "plotly+memoria_vial"


# --- Precarga del modelo de embeddings -----------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def precargar_embeddings() -> threading.Thread:
    """Carga e5 en segundo plano al arrancar el servidor, para que la primera pregunta no espere."""
    def _cargar() -> None:
        try:
            from grafo.embeddings import consulta
            consulta("calentamiento")
        except Exception:  # noqa: BLE001 — si falla, se cargará en la primera pregunta
            pass

    hilo = threading.Thread(target=_cargar, name="precarga-embeddings", daemon=True)
    hilo.start()
    return hilo


# --- Datos cacheados --------------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def geojson(nombre: str) -> dict | list:
    return json.loads((config.GEO / nombre).read_text(encoding="utf-8"))


@st.cache_data(ttl=3600, show_spinner=False)
def pois(tipo: str) -> list[dict]:
    feats = geojson("pois.geojson")["features"]
    return [dict(p["properties"], lon=p["geometry"]["coordinates"][0], lat=p["geometry"]["coordinates"][1])
            for p in feats if p["properties"]["tipo"] == tipo]


@st.cache_data(ttl=60, show_spinner=False)
def fecha_referencia():
    return consultas.fecha_referencia()


@st.cache_data(ttl=60, show_spinner=False)
def datos_mapa(desde: str, hasta: str, modalidad, medio, franja, sector) -> pd.DataFrame:
    return pd.DataFrame(consultas.incidentes_mapa(desde, hasta, modalidad, medio, franja, sector))


@st.cache_data(ttl=60, show_spinner=False)
def serie() -> pd.DataFrame:
    return pd.DataFrame(consultas.serie_diaria())


@st.cache_data(ttl=60, show_spinner=False)
def heat() -> pd.DataFrame:
    return pd.DataFrame(consultas.franja_por_dia())


@st.cache_data(ttl=60, show_spinner=False)
def calidad() -> pd.DataFrame:
    return pd.DataFrame(consultas.calidad_pln())


@st.cache_data(ttl=60, show_spinner=False)
def intervenciones() -> pd.DataFrame:
    filas, _, _ = consultas.efecto_intervencion(tipo="patrullaje reforzado")
    return pd.DataFrame(filas)


@st.cache_data(ttl=60, show_spinner=False)
def resumen_semanal(ref) -> dict:
    return consultas.resumen_semanal(ref)


@st.cache_data(ttl=300, show_spinner=False)
def documentos() -> list[dict]:
    return consultas.documentos()


def limpiar_cache() -> None:
    st.cache_data.clear()


# --- Avisos y encabezados --------------------------------------------------------------------------
def aviso_compacto() -> None:
    st.caption(f":material/science: **{config.ETIQUETA_SINTETICO}** · incidentes simulados, red vial real (OSM). "
               "Sin datos de personas (Ley 29733).")


def encabezado(titulo: str, subtitulo: str) -> None:
    st.markdown(f"## {titulo}")
    st.caption(subtitulo)


# --- Modo administrador ------------------------------------------------------------------------------
def es_admin() -> bool:
    """Sin clave configurada y con Neo4j local (desarrollo en tu PC), los controles se ven como antes."""
    if not config.ADMIN_PASSWORD:
        return config.NEO4J_URI.startswith(("bolt://localhost", "neo4j://localhost", "bolt://127.0.0.1"))
    return bool(st.session_state.get("admin"))


def panel_admin() -> None:
    """Acceso en la barra lateral. Sin ADMIN_PASSWORD configurada, el modo admin no existe."""
    if not config.ADMIN_PASSWORD:
        return
    with st.sidebar.expander(":material/lock: Administración", expanded=False):
        if es_admin():
            st.success("Modo administrador activo", icon=":material/verified_user:")
            if st.button("Salir del modo administrador", use_container_width=True):
                st.session_state["admin"] = False
                st.rerun()
            return
        with st.form("login-admin", clear_on_submit=True, border=False):
            clave = st.text_input("Clave", type="password", label_visibility="collapsed", placeholder="Clave de administrador")
            if st.form_submit_button("Entrar", use_container_width=True):
                if hmac.compare_digest(clave.encode(), config.ADMIN_PASSWORD.encode()):
                    st.session_state["admin"] = True
                    st.rerun()
                else:
                    st.error("Clave incorrecta")


# --- Trazabilidad -----------------------------------------------------------------------------------
def mostrar_fuente(cita: str) -> None:
    """PROV-O en acción: de la cita al relato original o a la página del PDF con su URL oficial."""
    cita = cita.strip("[] ")
    m = RE_CITA_DOC.fullmatch(f"[{cita}]")
    if re.fullmatch(r"R-\d{6}", cita):
        r = consultas.reporte(cita)
        if not r:
            st.error("La cita no existe en el grafo.")
            return
        st.markdown(f"### :material/description: {r['id']}")
        st.markdown(f"**{r['modalidad'] or 'Sin modalidad'}** · {r['fecha']} {r['hora']}")
        st.info(r["texto"], icon=":material/format_quote:")
        st.markdown(
            f"- **Lugar:** {r['via']} cdra. {r['cuadra']} · tramo `{r['tramo']}` · {r['sector'] or 'sin sector'}\n"
            f"- **Medio:** {r['medio'] or '—'} · **franja:** {r['franja']} · **ICCS:** {r['iccs']}\n"
            f"- **Ingreso:** {r['fecha_ingreso']} por {r['canal']} (tipo `{r['tipo']}`)")
        st.caption("Cadena PROV-O: (:Incidente)-[:DERIVADO_DE]->(:Fuente:Reporte)")
    elif m:
        p = consultas.pagina(m.group(1), int(m.group(2)))
        if not p:
            st.error("La página citada no existe en el grafo.")
            return
        st.markdown(f"**{p['titulo']}** — página {p['pagina']} · `[{p['cita']} p.{p['pagina']}]`")
        st.link_button("Abrir PDF oficial", p["url"], icon=":material/open_in_new:")
        st.text_area("Texto extraído de la página", p["texto"], height=260, key=f"pag-{cita}", disabled=True)
    else:
        st.error("Formato de cita no reconocido. Usa R-000123 o INEI-7278873 p.30")


@st.dialog("Fuente citada", width="large")
def dialogo_fuente(cita: str) -> None:
    mostrar_fuente(cita)
