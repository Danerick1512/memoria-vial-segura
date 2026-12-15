"""Boletín para el turno siguiente. Los controles que modifican el grafo solo aparecen en modo administrador."""
from __future__ import annotations

from datetime import date

import streamlit as st

import config
from app import comun
from flujo.run_daily import dias_disponibles, ultimo_procesado

comun.encabezado("Boletín para el turno siguiente", "Se genera cada día desde el grafo: tramos calientes, "
                 "modalidades emergentes e intervenciones, con la fuente de cada dato.")

ultimo = ultimo_procesado()
pendientes = [d for d in dias_disponibles() if ultimo is None or d > ultimo]
boletines = sorted(config.BOLETINES.glob("boletin_*.md"))

k1, k2, k3 = st.columns(3)
k1.metric("Último día procesado", f"{ultimo:%d/%m/%Y}" if ultimo else "—", border=True)
k2.metric("Boletines generados", len(boletines), border=True)
k3.metric("Días pendientes de ingresar", len(pendientes), border=True)

if comun.es_admin():
    from flujo.run_daily import revertir_despues_de, simular
    from grafo.conexion import leer

    with st.container(border=True):
        st.markdown(":material/admin_panel_settings: **Controles de la demo** (modifican el grafo)")
        c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
        if c1.button("Ejecutar ciclo diario (siguiente día)", icon=":material/play_arrow:", disabled=not pendientes,
                     type="primary", use_container_width=True):
            antes = leer("MATCH (i:Incidente) RETURN count(i) AS n")[0]["n"]
            with st.spinner("Reportes → PLN → grafo → boletín…"):
                res = simular(1)
            comun.limpiar_cache()
            if res:
                r = res[0]
                st.toast(f"Día {r['fecha']}: {r['n_reportes']} reportes · {r['n_ok']} completos · "
                         f"{r['n_sin_tramo']} sin tramo. Incidentes: {antes} → {antes + r['n_reportes']}",
                         icon=":material/check_circle:")
            st.rerun()
        fecha = c2.date_input("Revertir el grafo a", date(2026, 10, 13), format="DD/MM/YYYY")
        if c3.button("Revertir", icon=":material/undo:", use_container_width=True):
            n = revertir_despues_de(fecha)
            comun.limpiar_cache()
            st.toast(f"Se borraron {n} incidentes posteriores al {fecha:%d/%m/%Y}.", icon=":material/undo:")
            st.rerun()

if not boletines:
    st.info("Aún no hay boletines. Ejecuta el flujo diario.", icon=":material/hourglass_empty:")
    st.stop()

c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
elegido = c1.selectbox("Boletín", boletines[::-1],
                       format_func=lambda p: date.fromisoformat(p.stem.replace("boletin_", "")).strftime("%d/%m/%Y"))
html = elegido.with_suffix(".html")
if html.exists():
    c2.download_button("Descargar HTML", html.read_bytes(), file_name=html.name, icon=":material/download:",
                       use_container_width=True)
with st.container(border=True):
    st.markdown(elegido.read_text(encoding="utf-8"))
