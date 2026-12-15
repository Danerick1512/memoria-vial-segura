"""El ciclo SECI (Nonaka y Takeuchi) y dónde se ve cada fase en la demo."""
from __future__ import annotations

import streamlit as st

from app import comun

comun.encabezado("Modelo SECI en la demo", "Cómo circula el conocimiento entre tácito y explícito, "
                 "y en qué pantalla se demuestra cada fase.")

FASES = [
    ("Socialización", "tácito → tácito", ":material/groups:",
     "Serenos y efectivos comparten lo que observan en la calle durante el relevo de turno.",
     "El boletín se lee en el relevo; los relatos libres conservan la voz del sereno.", "paginas/boletin.py", "Boletín"),
    ("Externalización", "tácito → explícito", ":material/edit_note:",
     "El relato libre se convierte en datos: vía, cuadra, hora, modalidad y medio.",
     "PLN (pln/extraer.py) y la tabla de evidencia de cada respuesta del chat.", "paginas/chat.py", "Chat"),
    ("Internalización", "explícito → tácito", ":material/school:",
     "El personal aprende los patrones y ajusta su patrullaje.",
     "Recomendaciones del boletín, preguntas al agente y comparación antes/después.", "paginas/dashboard.py", "Dashboard"),
    ("Combinación", "explícito → explícito", ":material/hub:",
     "Se integran reportes, OSM, intervenciones y estadísticas INEI/SIDPOL en un grafo con ontología.",
     "Grafo Neo4j, mapa y respuestas multi-salto del agente.", "paginas/mapa.py", "Mapa"),
]


def tarjeta(fase) -> None:
    nombre, flujo, icono, que, donde, pagina, etiqueta = fase
    with st.container(border=True):
        st.markdown(f"### {icono} {nombre}")
        st.caption(flujo)
        st.markdown(que)
        st.markdown(f"**En la demo:** {donde}")
        st.page_link(pagina, label=f"Ir a {etiqueta}", icon=":material/arrow_forward:")


st.caption("Se recorre en sentido horario: Socialización → Externalización → Combinación → Internalización → "
           "y vuelta a empezar con lo aprendido en la calle.")
fila1 = st.columns(2, gap="medium")
fila2 = st.columns(2, gap="medium")
with fila1[0]:
    tarjeta(FASES[0])
with fila1[1]:
    tarjeta(FASES[1])
with fila2[0]:
    tarjeta(FASES[2])
with fila2[1]:
    tarjeta(FASES[3])

st.info("Cada respuesta cita su fuente (PROV-O), de modo que el conocimiento combinado sigue siendo verificable.",
        icon=":material/verified:")
