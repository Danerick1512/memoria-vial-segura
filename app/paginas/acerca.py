"""Acerca del proyecto: qué es, cómo está hecho y qué límites tiene."""
from __future__ import annotations

import streamlit as st

import config
from app import comun

comun.encabezado("Acerca de Memoria Vial Segura", "Curso Gestión del Conocimiento · FISI–UNMSM · 2026-II")

st.markdown("""
**Memoria Vial Segura** es una base de conocimiento delictivo a nivel de calle del distrito de **Los Olivos (Lima)**.
Convierte relatos libres de serenazgo en conocimiento explícito, verificable y consultable.
""")

st.markdown("#### Arquitectura")
st.graphviz_chart("""
digraph {
  rankdir=LR; bgcolor="transparent";
  node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=11 color="#9ec5f4" fillcolor="#f3f6fb"];
  edge [color="#5b6577" arrowsize=0.7];
  osm [label="OpenStreetMap\\nvías y POIs"]; corpus [label="Corpus oficial\\n61 PDF INEI · SIDPOL"];
  rep [label="Reportes diarios\\n(sintéticos)"]; pln [label="PLN\\nreglas + spaCy"];
  neo [label="Neo4j\\ngrafo + índices\\nvectorial y full-text" fillcolor="#cde2fb" color="#256abf"];
  bol [label="Boletín"]; ag [label="Agente GraphRAG\\ncon citas"]; app [label="Esta app\\n(Streamlit)" fillcolor="#cde2fb" color="#256abf"];
  osm -> neo; corpus -> neo; rep -> pln -> neo; neo -> bol -> app; neo -> ag -> app;
}
""", use_container_width=True)

c1, c2 = st.columns(2, gap="large")
with c1:
    st.markdown("#### Componentes")
    st.markdown("""
- **Grafo:** Neo4j 5 con APOC, ontología alineada a ICCS (UNODC) y procedencia PROV-O.
- **PLN:** reglas, gazetteer de vías de OSM y spaCy; LLM opcional como respaldo.
- **Agente:** router → Cypher plantilla → Text2Cypher de solo lectura → búsqueda híbrida → síntesis con citas verificadas.
- **Embeddings locales:** `intfloat/multilingual-e5-small`.
- **Despliegue:** servidor propio (VPS) con Docker Compose y HTTPS.
""")
with c2:
    st.markdown("#### Límites y privacidad")
    st.warning(f"**{config.ETIQUETA_SINTETICO}.** La red vial y los puntos de interés son reales (OpenStreetMap). "
               "Los 400 reportes son simulados y están calibrados con cifras agregadas INEI/SIDPOL.",
               icon=":material/science:")
    st.markdown("""
- No hay datos de personas (Ley N.° 29733): solo incidentes y patrones.
- Los sectores de patrullaje son ficticios (k-means).
- La comparación antes/después de una intervención es descriptiva, no causal.
- No es un sistema institucional en producción.
""")
