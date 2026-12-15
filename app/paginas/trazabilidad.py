"""Trazabilidad (PROV-O): buscar un reporte o un documento oficial y ver la fuente original."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from agente import consultas
from app import comun

comun.encabezado("Trazabilidad", "Toda respuesta remonta a su fuente: un reporte [R-000123] o una página oficial "
                 "[INEI-7278873 p.30]. Busca aquí cualquiera de las dos.")

t_rep, t_doc, t_cita = st.tabs([":material/description: Reportes", ":material/menu_book: Documentos oficiales",
                                ":material/tag: Por código de cita"])

with t_rep:
    q = st.text_input("Buscar en los relatos", placeholder="Ej.: paradero, moto, R-000350, Tomás Valle…",
                      key="buscar-reporte")
    filas = consultas.buscar_reportes_lista(q, limite=200)
    if not filas:
        st.info("Ningún reporte coincide.", icon=":material/search_off:")
    else:
        izq, der = st.columns([1, 1], gap="large")
        with izq:
            df = pd.DataFrame(filas)
            sel = st.dataframe(df, hide_index=True, use_container_width=True, height=460, on_select="rerun",
                               selection_mode="single-row",
                               column_config={"id": "Reporte", "fecha": "Fecha", "modalidad": "Modalidad", "via": "Vía",
                                              "cuadra": "Cdra."})
            st.caption(f"{len(df)} reportes{' (máx. 200)' if len(df) == 200 else ''}. Selecciona uno.")
        with der:
            elegidas = sel.selection.rows if sel and sel.selection else []
            comun.mostrar_fuente(df.iloc[elegidas[0] if elegidas else 0]["id"])

with t_doc:
    docs = comun.documentos()
    if not docs:
        st.info("No hay documentos cargados en el grafo.", icon=":material/info:")
    else:
        categorias = sorted({d["categoria"] for d in docs if d["categoria"]})
        c1, c2 = st.columns([3, 2])
        texto = c1.text_input("Buscar por título", key="buscar-doc")
        cat = c2.selectbox("Categoría", [None, *categorias], format_func=lambda x: "Todas" if x is None else x)
        lista = [d for d in docs if (not texto or texto.lower() in (d["titulo"] or "").lower())
                 and (cat is None or d["categoria"] == cat)]
        if not lista:
            st.info("Ningún documento coincide.", icon=":material/search_off:")
        else:
            doc = st.selectbox(f"Documento ({len(lista)})", lista, format_func=lambda d: f"{d['titulo']} · {d['cita']}")
            if doc["paginas"]:
                pag = st.select_slider("Página", options=doc["paginas"], value=doc["paginas"][0])
                comun.mostrar_fuente(f"{doc['cita']} p.{pag}")
            else:
                st.link_button("Abrir PDF oficial", doc["url"], icon=":material/open_in_new:")

with t_cita:
    cita = st.text_input("Código de cita", "R-000350", help="Formato R-000123 o INEI-7278873 p.30")
    if cita:
        comun.mostrar_fuente(cita)
