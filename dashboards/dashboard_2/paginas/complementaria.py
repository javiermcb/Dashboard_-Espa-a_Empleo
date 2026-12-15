import re

import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("Empleo juvenil: información complementaria")
st.caption("Material que no responde a las dos preguntas principales, pero que se mantiene como contexto: cifras clave, matriz del paro por comunidad, temporalidad, jornada parcial y sectores. Tasas de actividad, empleo y paro de la población joven por comunidad autónoma. Fuente: INE, Encuesta de Población "
           "Activa (medias anuales). La EPA no publica el grupo 16-29: se usan sus grupos de edad más jóvenes. "
           "Es una encuesta: su paro no coincide con el paro registrado del SEPE (Dashboard 3), que cuenta a los inscritos como demandantes.")

if not datos.hay("mart_tasas_epa"):
    st.info("Esta carga no incluye todavía las tasas de la EPA.")
    st.stop()

EDADES = {"Menores de 25 años": "Todos", "De 16 a 19 años": "16-19 años", "De 20 a 24 años": "20-24 años"}  # opciones del selector (EPA)
EDAD_TXT = {"Menores de 25 años": "16-24 años", "De 16 a 19 años": "16-19 años", "De 20 a 24 años": "20-24 años"}  # en títulos y textos, el rango real
AYUDA_EDAD = "«Todos» es el conjunto de los jóvenes de 16 a 24 años; 16-19 y 20-24 son sus dos tramos."
ETIQUETA_EDAD = {**EDAD_TXT, "De 25 a 54 años": "25-54 años", "De 55 y más años": "55 y más años", "Total": "Total (16 y más)"}
edad = st.radio("Grupo de edad", list(EDADES), format_func=EDADES.get, horizontal=True, help=AYUDA_EDAD)
etiqueta = EDAD_TXT[edad]
INDICADORES = ("Tasa de actividad", "Tasa de empleo", "Tasa de paro")

todo = datos.q(f"""SELECT e.anyo, e.territorio_id, t.nombre, e.indicador, e.edad, e.sexo, e.tasa
                   FROM mart_tasas_epa e LEFT JOIN dim_territorio t USING (territorio_id) WHERE e.anyo >= {datos.DESDE}""")
d = todo[(todo.edad == edad) & (todo.sexo == "Ambos sexos")]
if d.empty:
    st.info("Sin datos para este grupo de edad en esta carga.")
    st.stop()
ultimo = int(d.anyo.max())
nac = d[d.territorio_id == "N00"].pivot_table(index="anyo", columns="indicador", values="tasa").sort_index()
ccaa = d[d.territorio_id != "N00"].copy()
ccaa["nombre"] = ccaa.nombre.map(g.corto)
nac_total = todo[(todo.edad == "Total") & (todo.sexo == "Ambos sexos") & (todo.territorio_id == "N00")].pivot_table(
    index="anyo", columns="indicador", values="tasa").sort_index()
primero = int(nac.index.min())

# Eurostat (tabla opcional): España frente a la UE-27. «zona» solo está en las cargas posteriores a esta función
eu = datos.q(f"SELECT * FROM fact_eurostat WHERE anyo >= {datos.DESDE}") if datos.hay("fact_eurostat") else pd.DataFrame()
eu = eu if "zona" in eu.columns else pd.DataFrame()


def comparar(serie, edades, titulo_y, alto=300, resaltar=None):
    """Líneas España / UE-27 de una serie de Eurostat para las edades pedidas; devuelve el DataFrame largo (vacío si no hay datos)."""
    d = eu[(eu.serie == serie) & eu.categoria.isin(edades)].dropna(subset=["valor"]).copy()
    if d.empty:
        return d
    d["serie_"] = d.zona + ", " + d.categoria
    d["fecha"] = d.anyo.astype(str) + "-01-01"
    orden = [f"{z}, {e}" for e in edades for z in ("España", "UE-27") if f"{z}, {e}" in set(d.serie_)]
    im.lineas_etiquetadas(d.rename(columns={"valor": "tasa"})[["fecha", "tasa", "serie_"]], "fecha", "tasa", "serie_", fmt=",.1f", titulo_y=titulo_y,
                          orden_series=orden, resaltar=resaltar or orden[0], alto=alto)
    return d

# --- cifras clave con su evolución ------------------------------------------------------------------------------
paro = nac.get("Tasa de paro")
tarjetas = []
for ind in INDICADORES:
    if ind in nac and ultimo in nac.index:
        s = nac[ind].dropna()
        p = s.get(ultimo - 1)
        malo_sube = ind == "Tasa de paro"
        tarjetas.append(dict(titulo=f"{ind}, {etiqueta}, {ultimo}", valor=g.pct(s[ultimo]), delta=im.delta_pp(s[ultimo], p),
                             bueno=None if p is None else ((s[ultimo] <= p) if malo_sube else (s[ultimo] >= p)),
                             nota=f"frente a {ultimo - 1}", serie=s.tolist(), desde=int(s.index.min()), hasta=ultimo))
if paro is not None and "Tasa de paro" in nac_total:
    cociente = (paro / nac_total["Tasa de paro"]).dropna()
    if ultimo in cociente.index:
        tarjetas.append(dict(titulo=f"Paro de los {etiqueta} frente al paro total, {ultimo}", valor=f"{g.es(cociente[ultimo], 1)} ×",
                             nota="veces la tasa de todos", serie=cociente.tolist(), desde=int(cociente.index.min()), hasta=ultimo))
im.tarjetas(tarjetas)


# --- dónde y cuándo: mapa de calor del paro ---------------------------------------------------------------------
st.subheader(f"Dónde y cuándo: paro de los {etiqueta}, comunidad a comunidad")
calor = ccaa[ccaa.indicador == "Tasa de paro"].dropna(subset=["tasa"])
orden = calor[calor.anyo == ultimo].sort_values("tasa", ascending=False).nombre.tolist()
g.mapa_calor(calor, "nombre", "anyo", "tasa", fmt=",.0f", orden_filas=orden, orden_cols=sorted(calor.anyo.unique()), titulo="Tasa de paro (%)", escala=g.ESCALA)
st.caption(f"Ordenadas por su valor en {ultimo}. Cuanto más oscuro, mayor la tasa; no es una clasificación de comunidades. Las tasas por comunidad vienen de una encuesta: en las comunidades pequeñas y en grupos de edad estrechos el error muestral puede ser grande, y diferencias de pocas décimas o un cambio de puesto no son significativos.")


# --- tabla de tasas por comunidad (sin colores de «mejor» o «peor») -----------------------------------------------
st.subheader("Tasas por comunidad")
anyos = sorted(ccaa.anyo.unique(), reverse=True)
anyo = st.selectbox("Año", anyos, index=0)
tabla = ccaa[ccaa.anyo == anyo].pivot_table(index="nombre", columns="indicador", values="tasa").reset_index()
if anyo in nac.index:
    tabla = pd.concat([nac.loc[[anyo]].reset_index(drop=True).assign(nombre="España"), tabla.sort_values("Tasa de actividad", ascending=False)], ignore_index=True)
tabla = tabla.rename(columns={"nombre": "Territorio"})[["Territorio", "Tasa de actividad", "Tasa de empleo", "Tasa de paro"]]
cfg = {k: st.column_config.NumberColumn(k, format="%.1f %%") for k in tabla.columns[1:]}
st.dataframe(tabla, hide_index=True, width="stretch", column_config=cfg, height=min(35 * (len(tabla) + 1) + 3, 780))
st.caption(f"Medias anuales de la EPA ({etiqueta}). En la primera fila, la media de España.")

# --- 06 tipo de contrato y jornada, España frente a la UE-27 -------------------------------------------------------
st.subheader("Temporalidad y jornada parcial")
if not eu.empty and eu.serie.isin(["temporalidad_ue", "parcialidad_ue"]).any():
    ind_c = st.radio("Indicador", ["Contrato temporal", "Jornada parcial"], horizontal=True, key="ind_contrato")
    serie_c, tit_c = (("temporalidad_ue", "% de asalariados con contrato temporal") if ind_c == "Contrato temporal"
                      else ("parcialidad_ue", "% de ocupados a tiempo parcial"))
    d_c = comparar(serie_c, ["15-29", "15-64"], tit_c, alto=320, resaltar="España, 15-29")
    if not d_c.empty:
        u_c = d_c[d_c.anyo == d_c.anyo.max()].set_index(["zona", "categoria"]).valor
        a_c = int(d_c.anyo.max())
        if {("España", "15-29"), ("España", "15-64"), ("UE-27", "15-29")} <= set(u_c.index):
            st.caption(f"En {a_c}, el {g.pct(u_c[('España', '15-29')])} de los jóvenes de 15 a 29 años en España ({'asalariados con contrato temporal' if serie_c == 'temporalidad_ue' else 'ocupados a tiempo parcial'}), "
                       f"frente al {g.pct(u_c[('España', '15-64')])} de los de 15 a 64 años y al {g.pct(u_c[('UE-27', '15-29')])} de los jóvenes de la UE-27. "
                       "Fuente: Eurostat (encuesta de población activa).")
else:
    st.info("Esta carga no incluye todavía los datos de contrato y jornada.")

# --- dónde trabajan los jóvenes hoy (EPA: solo cuatro grandes sectores) ---------------------------------------------
oc = (datos.q(f"SELECT anyo, periodo, edad, sector, miles_ocupados FROM mart_ocupados_ccaa WHERE territorio_id = 'N00' AND sexo = 'Ambos sexos' AND anyo >= {datos.DESDE}")
      if datos.hay("mart_ocupados_ccaa") else pd.DataFrame())
if not oc.empty and (oc.sector == "Servicios").any():
    st.subheader("Dónde trabajan los jóvenes")
    jovenes = {"Menores de 25 años": ["De 16 a 19 años", "De 20 a 24 años"], "De 16 a 19 años": ["De 16 a 19 años"], "De 20 a 24 años": ["De 20 a 24 años"]}[edad]
    trimestres = oc.groupby("anyo").periodo.nunique()
    a_oc = int(trimestres[trimestres == 4].index.max())  # último año con los cuatro trimestres
    medio = (oc[(oc.anyo == a_oc) & (oc.sector != "Total")].groupby(["edad", "sector"]).miles_ocupados.mean())  # media anual, en miles
    jov, todos = medio.loc[medio.index.get_level_values("edad").isin(jovenes)].groupby("sector").sum(), medio.xs("Total", level="edad")
    SECTORES = ["Servicios", "Industria", "Construcción", "Agricultura"]
    reparto_oc = pd.concat([(jov / jov.sum() * 100).rename("pct").reset_index().assign(grupo=f"Ocupados de {etiqueta}"),
                            (todos / todos.sum() * 100).rename("pct").reset_index().assign(grupo="Todas las edades")], ignore_index=True)
    g.barras_grupo(reparto_oc, "sector", "grupo", "pct", fmt=",.1f", orden_series=[f"Ocupados de {etiqueta}", "Todas las edades"], orden_cat=SECTORES, alto_fila=64,
                   titulo_val="% de los ocupados")
    st.caption(f"En {a_oc}, el {g.pct(jov['Servicios'] / jov.sum() * 100)} de los ocupados de {etiqueta} trabaja en servicios, frente al "
               f"{g.pct(todos['Servicios'] / todos.sum() * 100)} del conjunto de los ocupados. Fuente: INE, EPA (media de los cuatro trimestres). "
               "La EPA reparte los ocupados en cuatro grandes sectores; el detalle por rama (logística, hostelería…) no está en esta fuente.")

# --- dónde crece más el empleo (afiliación a la Seguridad Social por sección CNAE, todas las edades) ----------------
sec = (datos.q(f"SELECT anyo, seccion_cnae, afiliados, variacion, variacion_pct FROM mart_sectores_empleo WHERE seccion_cnae <> 'TODAS LAS SECCIONES' AND anyo >= {datos.DESDE}")
       if datos.hay("mart_sectores_empleo") else pd.DataFrame())
if not sec.empty and sec.variacion.notna().any():
    st.subheader("Dónde crece más el empleo")
    a_s = int(sec[sec.variacion.notna()].anyo.max())
    top = sec[(sec.anyo == a_s) & sec.variacion.notna()].nlargest(8, "variacion").copy()
    top["sector"] = top.seccion_cnae.map(lambda x: re.split(r"[;.] ", re.sub(r"^[A-Z]\.\s*", "", x))[0].capitalize())
    top["miles"] = top.variacion / 1000
    g.barras(top[["sector", "miles"]], "sector", "miles", fmt=",.1f", titulo_val=f"Miles de afiliados más que en {a_s - 1}")
    m = top.iloc[0]
    st.caption(f"Afiliados medios a la Seguridad Social (régimen general y autónomos), {a_s} frente a {a_s - 1}. Es donde más ha crecido el empleo, "
               f"no una previsión ni una medida de oportunidad para los jóvenes: {m.sector.lower()} suma {g.es(m.variacion)} afiliados ({g.pct(m.variacion_pct)} más). La afiliación por sector no se publica por edad, "
               "así que son todas las edades, no solo los jóvenes (para los jóvenes, ver «Dónde trabajan los jóvenes»). Fuente: Seguridad Social, "
               "afiliados medios por sección de actividad (CNAE 2009), último año completo.")

