"""Dashboard: tendencias, modalidades, franjas horarias, intervenciones y calidad del PLN."""
from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
from app import comun
from ontologia.catalogos import DIAS, FRANJAS

comun.encabezado("Dashboard", "Indicadores del periodo cargado (1 de agosto al último día procesado).")
s, c = comun.serie(), comun.calidad()
if s.empty:
    st.info("Sin incidentes cargados.")
    st.stop()

ref = comun.fecha_referencia()
semana = comun.resumen_semanal(ref)
resueltos = int((c["n_reportes"] - c["n_sin_tramo"]).sum()) if not c.empty else 0
k1, k2, k3, k4 = st.columns(4)
k1.metric("Incidentes", int(s["n"].sum()), delta=f"{semana['actual']} esta semana", delta_color="off", border=True)
k2.metric("Días procesados", len(c), border=True)
k3.metric("Tramo resuelto (PLN)", f"{100 * resueltos / max(1, c['n_reportes'].sum()):.1f} %", border=True)
k4.metric("Modalidades distintas", s["modalidad"].nunique(), border=True)

por_dia = s.groupby("fecha", as_index=False)["n"].sum()
por_dia["media7"] = por_dia["n"].rolling(7, min_periods=1).mean()
fig = go.Figure([
    go.Bar(x=por_dia["fecha"], y=por_dia["n"], name="Por día", marker_color=comun.AZUL[1],
           hovertemplate="%{x}: %{y} incidentes<extra></extra>"),
    go.Scatter(x=por_dia["fecha"], y=por_dia["media7"], name="Media de 7 días", line=dict(color=comun.SERIE_1, width=2.5),
               hovertemplate="%{x}: %{y:.1f} (media 7 días)<extra></extra>"),
])
fig.update_layout(title="Incidentes por día", hovermode="x unified", legend=dict(orientation="h", y=1.12, x=1, xanchor="right"),
                  yaxis_title="Incidentes", bargap=0.15, xaxis=dict(tickformat="%d/%m"))
st.plotly_chart(fig, use_container_width=True)

col1, col2 = st.columns(2, gap="large")
por_mod = s.groupby("modalidad", as_index=False)["n"].sum().sort_values("n")
fig = px.bar(por_mod, x="n", y="modalidad", orientation="h", title="Incidentes por modalidad",
             labels={"n": "Incidentes", "modalidad": ""}, text="n")
fig.update_traces(marker_color=comun.SERIE_1, textposition="outside", cliponaxis=False,
                  hovertemplate="%{y}: %{x}<extra></extra>")
fig.update_layout(bargap=0.25, height=430, xaxis=dict(range=[0, por_mod["n"].max() * 1.15]))
col1.plotly_chart(fig, use_container_width=True)

h = comun.heat()
tabla = h.pivot_table(index="franja", columns="dia", values="n", aggfunc="sum", fill_value=0)
tabla = tabla.reindex(index=[f[0] for f in FRANJAS], columns=DIAS, fill_value=0)
fig = go.Figure(go.Heatmap(z=tabla.values, x=[d.capitalize() for d in DIAS], y=[f.capitalize() for f in tabla.index],
                           colorscale=[[i / (len(comun.AZUL) - 1), c_] for i, c_ in enumerate(comun.AZUL)], xgap=3, ygap=3,
                           text=tabla.values, texttemplate="%{text}",
                           hovertemplate="%{y}, %{x}: %{z} incidentes<extra></extra>", showscale=False))
fig.update_layout(title="Franja horaria × día de la semana", height=430, yaxis=dict(autorange="reversed"))
col2.plotly_chart(fig, use_container_width=True)

iv = comun.intervenciones()
if not iv.empty:
    iv["tramo_txt"] = iv["via"].str.replace("Avenida ", "Av. ") + " cdra. " + iv["cuadra"].astype(str)
    fig = go.Figure([go.Bar(name="4 semanas antes", x=iv["tramo_txt"], y=iv["antes"], marker_color=comun.AZUL[2]),
                     go.Bar(name="4 semanas después", x=iv["tramo_txt"], y=iv["despues"], marker_color=comun.SERIE_2)])
    fig.update_layout(barmode="group", title=dict(text="Arrebatos antes y después del patrullaje reforzado<br><sup>Descriptivo, no causal</sup>"),
                      yaxis_title="Arrebatos", legend=dict(orientation="h", y=-0.35, x=0), bargap=0.3, height=430,
                      margin=dict(t=70))
    fig.update_traces(hovertemplate="%{x}: %{y}<extra>%{fullData.name}</extra>")
    col1.plotly_chart(fig, use_container_width=True)

if not c.empty:
    c = c[c["n_reportes"] > 0].copy()
    c["pct"] = 100 * (c["n_reportes"] - c["n_sin_tramo"]) / c["n_reportes"]
    fig = px.line(c, x="fecha", y="pct", title="Calidad del PLN: % de reportes con tramo resuelto por corrida",
                  labels={"fecha": "Corrida", "pct": "% con tramo"})
    fig.update_traces(line=dict(color=comun.SERIE_1, width=2), hovertemplate="%{x}: %{y:.0f} %<extra></extra>")
    fig.add_hline(y=85, line_dash="dot", line_color=comun.TINTA_SUAVE, annotation_text="meta 85 %",
                  annotation_position="bottom right")
    fig.update_yaxes(range=[0, 105])
    fig.update_xaxes(tickformat="%d/%m")
    fig.update_layout(height=430)
    col2.plotly_chart(fig, use_container_width=True)

eval_md = config.REPORTS / "eval_pln.md"
if eval_md.exists():
    with st.expander("Evaluación del PLN contra ground truth", icon=":material/fact_check:"):
        st.markdown(eval_md.read_text(encoding="utf-8"))
