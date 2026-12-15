"""Chat con el agente GraphRAG: respuestas con citas que abren su fuente."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
import llm
from agente.agente import responder
from app import comun

SUGERENCIAS = {
    ":material/two_wheeler: Robos en moto, 18 a 20 h":
        "¿Dónde se concentran los robos de celular desde moto entre 18:00 y 20:00 cerca de paraderos en la última semana?",
    ":material/local_police: Efecto del patrullaje":
        "¿Bajaron los arrebatos en los tramos con patrullaje reforzado en septiembre?",
    ":material/new_releases: Modalidades nuevas":
        "¿Qué modalidades nuevas aparecieron esta semana en vías sin registros el último mes?",
    ":material/menu_book: Cifras oficiales INEI":
        "¿Qué dice el INEI sobre la victimización en Lima Metropolitana?",
}

cab, acc = st.columns([6, 1], vertical_alignment="bottom")
with cab:
    comun.encabezado("Chat con el agente", "Responde con evidencia del grafo y cita cada fuente: "
                     "un reporte [R-000123] o una página oficial [INEI-8556475 p.19].")
with acc:
    if st.session_state.get("historial") and st.button("Reiniciar", icon=":material/refresh:",
                                                        use_container_width=True, help="Nueva conversación"):
        st.session_state["historial"] = []
        st.rerun()
modo = f"Claude ({config.LLM_MODEL}) + plantillas Cypher" if llm.disponible() else "reglas + plantillas Cypher"
st.caption(f":material/memory: Modo: {modo}")

historial: list = st.session_state.setdefault("historial", [])

if not historial:
    st.markdown("**Prueba una de estas preguntas:**")
    elegida = st.pills("Sugerencias", list(SUGERENCIAS), label_visibility="collapsed", key="sugerencia")
    if elegida:
        st.session_state["pregunta"] = SUGERENCIAS[elegida]
        del st.session_state["sugerencia"]


def mostrar(k: int, r) -> None:
    with st.chat_message("user", avatar=":material/person:"):
        st.write(r.pregunta)
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        st.markdown(r.texto)
        st.caption(f"{r.tipo} · {r.modo} · {r.latencia_s} s")
        if r.citas:
            st.markdown("**Fuentes citadas** (clic para abrir)")
            cols = st.columns(min(len(r.citas), 6))
            for j, cita in enumerate(r.citas[:12]):
                if cols[j % len(cols)].button(cita, key=f"cita-{k}-{j}", icon=":material/description:",
                                              use_container_width=True):
                    comun.dialogo_fuente(cita)
        if r.evidencia or r.cypher:
            t1, t2 = st.tabs([f"Evidencia ({len(r.evidencia)} filas)", "Cypher ejecutado"])
            with t1:
                if r.evidencia:
                    df = pd.DataFrame(r.evidencia).drop(columns=["texto", "lat", "lon", "embedding"], errors="ignore")
                    st.dataframe(df, use_container_width=True, hide_index=True)
                else:
                    st.caption("Sin filas de evidencia.")
            with t2:
                for c in r.cypher:
                    st.code(c, language="cypher")
                st.json({k2: v for k2, v in r.parametros.items() if v not in (None, False)}, expanded=False)


for k, r in enumerate(historial):
    mostrar(k, r)

escrita = st.chat_input("Pregunta sobre incidentes, intervenciones o estadísticas de Los Olivos…")
pregunta = escrita or st.session_state.pop("pregunta", None)
if pregunta:
    with st.chat_message("user", avatar=":material/person:"):
        st.write(pregunta)
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        with st.spinner("Consultando el grafo…"):
            respuesta = responder(pregunta)
    historial.append(respuesta)
    st.rerun()
