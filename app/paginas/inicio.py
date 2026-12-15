"""Portada: el estado del distrito en una mirada y accesos a cada sección."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from agente import consultas
from app import comun

ref = comun.fecha_referencia()
st.markdown("# Memoria Vial Segura")
st.markdown("Base de conocimiento delictivo **a nivel de calle** del distrito de **Los Olivos (Lima)**. "
            "Cada día los reportes pasan por PLN, actualizan un grafo Neo4j donde **cada hecho guarda su fuente**, "
            "y un agente GraphRAG responde citando el reporte o la página oficial de origen.")

semana = comun.resumen_semanal(ref)
c = comun.calidad()
total = int(comun.serie()["n"].sum()) if not comun.serie().empty else 0
resueltos = 100 * (c["n_reportes"] - c["n_sin_tramo"]).sum() / max(1, c["n_reportes"].sum()) if not c.empty else 0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Incidentes, últimos 7 días", semana["actual"], delta=int(semana["actual"] - semana["previa"]),
          delta_color="inverse", help="Comparado con los 7 días anteriores. Bajar es bueno.", border=True)
k2.metric("Modalidades activas (7 días)", semana["modalidades_actual"],
          delta=int(semana["modalidades_actual"] - semana["modalidades_previa"]), delta_color="inverse", border=True)
k3.metric("Incidentes en el grafo", f"{total:,}".replace(",", " "), help="Desde el 1 de agosto de 2026", border=True)
k4.metric("Tramo resuelto por el PLN", f"{resueltos:.1f} %", border=True)
st.caption(f"Datos al **{ref:%d/%m/%Y}** (último día procesado).")

izq, der = st.columns([2, 1], gap="large")
with izq:
    st.markdown("#### :material/local_fire_department: Tramos calientes de las últimas 72 horas")
    filas, _, _ = consultas.tramos_calientes(ref.isoformat(), dias=3, top=3)
    planos = [dict(t, franja=f["franja"]) for f in filas for t in f["top"]]
    if planos:
        df = pd.DataFrame(planos).sort_values("incidentes", ascending=False).head(8)
        df["lugar"] = df["via"].str.replace("Avenida ", "Av. ") + " cdra. " + df["cuadra"].astype(str)
        df["modalidades"] = df["modalidades"].apply(lambda m: ", ".join(x for x in m if x))
        df["reportes"] = df["reportes"].apply(lambda r: " ".join(r[:3]))
        st.dataframe(df[["lugar", "franja", "incidentes", "modalidades"]], hide_index=True,
                     use_container_width=True,
                     column_config={"lugar": "Tramo", "franja": "Franja", "sector": "Sector",
                                    "incidentes": st.column_config.ProgressColumn("Incidentes", format="%d", min_value=0,
                                                                                  max_value=int(df["incidentes"].max())),
                                    "modalidades": "Modalidades", "reportes": "Fuentes"})
    else:
        st.info("Sin incidentes en las últimas 72 horas.")
with der:
    st.markdown("#### :material/explore: Empieza por aquí")
    st.page_link("paginas/chat.py", label="Pregunta al agente", icon=":material/forum:",
                 help="Respuestas con citas verificables")
    st.page_link("paginas/mapa.py", label="Explora el mapa por tramo", icon=":material/map:")
    st.page_link("paginas/boletin.py", label="Lee el boletín del turno", icon=":material/newspaper:")
    st.page_link("paginas/dashboard.py", label="Mira las tendencias", icon=":material/monitoring:")
    st.page_link("paginas/trazabilidad.py", label="Sigue una cita hasta su fuente", icon=":material/account_tree:")
    with st.container(border=True):
        st.markdown("**Cómo se construye el conocimiento**")
        st.markdown("Relato del sereno → PLN (vía, cuadra, hora, modalidad) → grafo con procedencia PROV-O → "
                    "boletín y agente con citas.")
        st.page_link("paginas/seci.py", label="Ver el ciclo SECI", icon=":material/autorenew:")
