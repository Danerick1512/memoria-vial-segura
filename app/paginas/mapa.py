"""Mapa de incidentes por tramo, con filtros, leyenda, capa de calor y detalle de cada tramo."""
from __future__ import annotations

import folium
import streamlit as st
from folium.plugins import HeatMap
from shapely import wkt
from streamlit_folium import st_folium

import config
from app import comun
from ontologia.catalogos import FRANJAS, MEDIOS, MODALIDAD

comun.encabezado("Mapa de incidentes por tramo", "Cada tramo es una cuadra de OpenStreetMap. Color y grosor indican "
                 "cuántos incidentes registra el conjunto filtrado; no es una predicción de riesgo.")

ref = comun.fecha_referencia()
sectores = comun.geojson("sectores.json")
with st.sidebar:
    st.markdown("### :material/filter_alt: Filtros del mapa")
    rango = st.date_input("Rango de fechas", (config.FECHA_INICIO, ref), min_value=config.FECHA_INICIO, max_value=ref,
                          format="DD/MM/YYYY")
    mod = st.selectbox("Modalidad", [None, *MODALIDAD], format_func=lambda m: "Todas" if m is None else MODALIDAD[m]["nombre"])
    medio = st.selectbox("Medio", [None, *MEDIOS], format_func=lambda m: "Todos" if m is None else m.capitalize())
    franja = st.selectbox("Franja horaria", [None, *[f[0] for f in FRANJAS]],
                          format_func=lambda f: "Todas" if f is None else f.capitalize())
    sector = st.selectbox("Sector de patrullaje", [None, *[s["id"] for s in sectores]],
                          format_func=lambda s: "Todos" if s is None else next(x["nombre"] for x in sectores if x["id"] == s))
    st.markdown("**Capas**")
    ver_paraderos = st.toggle("Paraderos (OSM)", value=True)
    ver_calor = st.toggle("Mapa de calor", value=False)

if isinstance(rango, tuple) and len(rango) == 2:
    desde, hasta = rango
else:
    st.sidebar.info("Elige también la fecha final; mientras tanto se muestra todo el periodo.", icon=":material/info:")
    desde, hasta = config.FECHA_INICIO, ref

df = comun.datos_mapa(desde.isoformat(), hasta.isoformat(), mod, medio, franja, sector)

k1, k2, k3 = st.columns(3)
k1.metric("Tramos con incidentes", len(df), border=True)
k2.metric("Incidentes en el filtro", int(df["n"].sum()) if not df.empty else 0, border=True)
k3.metric("Máximo en un tramo", int(df["n"].max()) if not df.empty else 0, border=True)

mapa = folium.Map(location=[-11.965, -77.073], zoom_start=14, tiles="CartoDB positron", control_scale=True)
folium.GeoJson(comun.geojson("limite.geojson"), name="Límite de Los Olivos",
               style_function=lambda _: {"color": "#52514e", "weight": 2, "fillOpacity": 0, "dashArray": "6 4"}).add_to(mapa)
for s in sectores:
    activo = sector is None or s["id"] == sector
    folium.Marker([s["lat"], s["lon"]], tooltip=s["nombre"],
                  icon=folium.DivIcon(html=f"<div style='font:600 12px Inter,sans-serif;color:#fff;background:"
                                           f"{'#184f95' if activo else '#9aa4b2'};border-radius:10px;padding:1px 7px;"
                                           f"display:inline-block'>{s['id']}</div>")).add_to(mapa)
if ver_paraderos:
    capa = folium.FeatureGroup(name="Paraderos (OSM)")
    for p in comun.pois("paradero"):
        folium.CircleMarker([p["lat"], p["lon"]], radius=2.5, color="#52514e", fill=True, fill_opacity=0.7, weight=1,
                            tooltip=f"Paradero: {p['nombre']}").add_to(capa)
    capa.add_to(mapa)
if not df.empty:
    maximo = int(df["n"].max())
    capa_t = folium.FeatureGroup(name="Tramos con incidentes")
    puntos = []
    for _, f in df.iterrows():
        geom = wkt.loads(f["wkt"])
        paso = min(len(comun.AZUL) - 1, 2 + int(4 * (f["n"] - 1) / max(1, maximo - 1)))
        folium.PolyLine([(y, x) for x, y in geom.coords], color=comun.AZUL[paso], weight=4 + min(f["n"], 6), opacity=0.9,
                        tooltip=f"<b>{f['via']} cdra. {f['cuadra']}</b><br>{f['n']} incidentes · sector {f['sector']}<br>"
                                f"{' '.join(f['reportes'][:4])}").add_to(capa_t)
        c = geom.centroid
        puntos.append([c.y, c.x, float(f["n"])])
    capa_t.add_to(mapa)
    if ver_calor:
        HeatMap(puntos, name="Calor", radius=22, blur=18, min_opacity=0.3, max_val=maximo).add_to(mapa)
    if sector:
        lats, lons = [p[0] for p in puntos], [p[1] for p in puntos]
        mapa.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]])
folium.LayerControl(collapsed=True).add_to(mapa)

st_folium(mapa, height=560, use_container_width=True, returned_objects=[])

maximo = int(df["n"].max()) if not df.empty else 1
chips = "".join(f"<span style='display:inline-block;width:28px;height:8px;border-radius:4px;background:{c};margin-right:2px'></span>"
                for c in comun.AZUL[2:])
st.markdown(f"<div style='font-size:0.85rem;color:#5b6577'>Incidentes por tramo &nbsp; 1 {chips} {maximo} "
            "&nbsp;·&nbsp; ● paradero &nbsp;·&nbsp; S1…S7 sectores de patrullaje (ficticios, k-means)</div>",
            unsafe_allow_html=True)

if df.empty:
    st.info("No hay incidentes con estos filtros.", icon=":material/search_off:")
    st.stop()

st.markdown("#### Detalle por tramo")
orden = df.sort_values("n", ascending=False).reset_index(drop=True)
izq, der = st.columns([1, 1], gap="large")
with izq:
    tabla = orden[["via", "cuadra", "sector", "n"]].head(25)
    sel = st.dataframe(tabla, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                       column_config={"via": "Vía", "cuadra": "Cdra.", "sector": "Sector",
                                      "n": st.column_config.ProgressColumn("Incidentes", format="%d", min_value=0,
                                                                           max_value=int(orden["n"].max()))})
    st.caption("Selecciona una fila para ver sus reportes.")
with der:
    filas = sel.selection.rows if sel and sel.selection else []
    t = orden.iloc[filas[0] if filas else 0]
    st.markdown(f"**{t['via']} cdra. {t['cuadra']}** · sector {t['sector']} · {t['n']} incidentes")
    from agente import consultas
    for r in consultas.reportes_de_tramo(t["tramo"], desde.isoformat(), hasta.isoformat())[:10]:
        with st.container(border=True):
            st.markdown(f"`{r['reporte']}` · {r['fecha']} {r['hora']} · **{r['modalidad'] or '—'}** · {r['medio'] or '—'}")
            st.caption(r["texto"])
