import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("El empleo no llega igual: actividad, empleo y paro de los jóvenes")
st.caption("Tasas de actividad, empleo y paro de la población joven. Fuentes: INE, Encuesta de Población Activa (medias anuales) y Eurostat. "
           "La EPA no publica el grupo 16-29: se usan sus grupos de edad más jóvenes, y Eurostat usa 15-24 y 15-29. Son encuestas: su paro no "
           "coincide con el paro registrado del SEPE. Las cifras clave, la matriz por comunidad, la temporalidad y los sectores están en «Información complementaria».")

if not datos.hay("mart_tasas_epa"):
    st.info("Esta carga no incluye todavía las tasas de la EPA.")
    st.stop()

EDADES = {"Menores de 25 años": "Todos", "De 16 a 19 años": "16-19 años", "De 20 a 24 años": "20-24 años"}  # opciones del selector (EPA)
EDAD_TXT = {"Menores de 25 años": "16-24 años", "De 16 a 19 años": "16-19 años", "De 20 a 24 años": "20-24 años"}  # en títulos y textos, el rango real
AYUDA_EDAD = "«Todos» es el conjunto de los jóvenes de 16 a 24 años; 16-19 y 20-24 son sus dos tramos."
ETIQUETA_EDAD = {**EDAD_TXT, "De 25 a 54 años": "25-54 años", "De 55 y más años": "55 y más años", "Total": "Total (16 y más)"}
INDICADORES = ("Tasa de actividad", "Tasa de empleo", "Tasa de paro")
FUENTE_INE = "INE, Encuesta de Población Activa (medias anuales)"
FUENTE_EU = "Eurostat, a partir de la encuesta de población activa"
CAUTELA = "Las tasas por comunidad vienen de una encuesta: en las comunidades pequeñas y en grupos de edad estrechos el error muestral puede ser grande."

todo = datos.q(f"""SELECT e.anyo, e.territorio_id, t.nombre, e.indicador, e.edad, e.sexo, e.tasa
                   FROM mart_tasas_epa e LEFT JOIN dim_territorio t USING (territorio_id) WHERE e.anyo >= {datos.DESDE}""")

# Eurostat (tabla opcional): España frente a la UE-27. «zona» solo está en las cargas posteriores a esta función
eu = datos.q(f"SELECT * FROM fact_eurostat WHERE anyo >= {datos.DESDE}") if datos.hay("fact_eurostat") else pd.DataFrame()
eu = eu if "zona" in eu.columns else pd.DataFrame()


def pp(v):
    return g.es(abs(v), 1)


def ine_nacional(indicador, edades, sexo="Ambos sexos"):
    """Serie nacional del INE (formato largo: anyo, edad, tasa) de un indicador para las edades pedidas."""
    return todo[(todo.territorio_id == "N00") & (todo.sexo == sexo) & (todo.indicador == indicador) & todo.edad.isin(edades)].dropna(subset=["tasa"])


def lineas_ine(df, col_serie, orden, titulo_y, resaltar=None, alto=320, cero=False):
    df = df.assign(fecha=df.anyo.astype(str) + "-01-01", serie=df[col_serie])
    im.lineas_etiquetadas(df[["fecha", "tasa", "serie"]], "fecha", "tasa", "serie", fmt=",.1f", titulo_y=titulo_y, orden_series=orden, resaltar=resaltar, alto=alto, cero=cero)


# =====================================================================================================================
# 1 · ¿Qué perfiles tienen más dificultades para acceder al empleo y cómo evolucionan?
# =====================================================================================================================
st.header("¿Qué perfiles tienen más dificultades para acceder al empleo y cómo evolucionan?")
c1, c2 = st.columns(2)
with c1:
    medida = st.radio("Medida", INDICADORES, index=2, horizontal=True, key="medida")
with c2:
    dim = st.radio("Comparar por", ["España frente a la UE-27", "Nivel educativo", "Edad", "Sexo"], horizontal=True, key="dim")
sufijo = {"Tasa de actividad": "actividad", "Tasa de empleo": "empleo", "Tasa de paro": "paro"}[medida]

if dim == "España frente a la UE-27":
    serie_ue = {"Tasa de paro": "paro_ue", "Tasa de empleo": "empleo_ue"}.get(medida)
    if serie_ue is None or eu.empty or not ((eu.serie == serie_ue) & (eu.categoria == "15-29")).any():
        st.info(f"Eurostat no aporta en esta carga la tasa de {sufijo} para comparar con la UE-27. Prueba con Paro o Empleo, o con otra dimensión.")
    else:
        ed_ue = "15-29"  # solo se ofrece el grupo 15-29
        d_ue = eu[(eu.serie == serie_ue) & (eu.categoria == ed_ue)].dropna(subset=["valor"]).assign(fecha=lambda x: x.anyo.astype(str) + "-01-01")
        orden = [z for z in ("España", "UE-27") if z in set(d_ue.zona)]
        im.lineas_etiquetadas(d_ue.drop(columns="serie").rename(columns={"valor": "tasa", "zona": "serie"})[["fecha", "tasa", "serie"]], "fecha", "tasa", "serie", fmt=",.1f",
                              titulo_y=f"Tasa de {sufijo}, {ed_ue} años (%)", orden_series=orden, resaltar="España", alto=320)
        u_ue = d_ue.pivot_table(index="anyo", columns="zona", values="valor").dropna()
        if {"España", "UE-27"} <= set(u_ue.columns) and not u_ue.empty:
            a_ue, a0 = int(u_ue.index.max()), int(u_ue.index.min())
            dif, dif0 = u_ue.loc[a_ue, "España"] - u_ue.loc[a_ue, "UE-27"], u_ue.loc[a0, "España"] - u_ue.loc[a0, "UE-27"]
            r.conclusion(f"En {a_ue}, la tasa de {sufijo} de los jóvenes de {ed_ue} años es del {g.pct(u_ue.loc[a_ue, 'España'])} en España y del {g.pct(u_ue.loc[a_ue, 'UE-27'])} "
                         f"en la UE-27: {pp(dif)} puntos {'más' if dif > 0 else 'menos'} en España; en {a0} la diferencia era de {pp(dif0)} puntos.")
        r.fuente(f"{int(d_ue.anyo.min())}-{int(d_ue.anyo.max())} (media anual)", FUENTE_EU, f"Grupo de edad {ed_ue}: no equivale a los grupos de la EPA del INE.")
elif dim == "Nivel educativo":
    est = eu[eu.serie == "paro_estudios_ue"] if not eu.empty else pd.DataFrame()
    if medida != "Tasa de paro":
        st.info("Por nivel educativo solo hay datos de paro (Eurostat, 15-24 años). Selecciona «Tasa de paro».")
    elif est.empty:
        st.info("Esta carga no incluye todavía el paro por nivel de estudios.")
    else:
        CORTO_N = {"Primaria y primera etapa de secundaria": "Hasta 1.ª etapa de secundaria", "Segunda etapa de secundaria y postsecundaria": "2.ª etapa de secundaria",
                   "Educación superior": "Educación superior"}
        anyos_est = sorted(est.anyo.unique())
        a_est = st.select_slider("Año", options=anyos_est, value=anyos_est[-1], key="anyo_est")
        d_est = est[est.anyo == a_est].assign(nivel=lambda x: x.categoria.map(CORTO_N)).dropna(subset=["nivel", "valor"])
        g.barras_grupo(d_est, "nivel", "zona", "valor", fmt=",.1f", orden_series=["España", "UE-27"], orden_cat=list(CORTO_N.values()),
                       titulo_val=f"Tasa de paro, 15-24 años, {a_est} (%)", alto_fila=64)
        es_ = est[est.zona == "España"].assign(nivel=lambda x: x.categoria.map(CORTO_N)).pivot_table(index="anyo", columns="nivel", values="valor")
        bajo, alto = CORTO_N["Primaria y primera etapa de secundaria"], CORTO_N["Educación superior"]
        if {bajo, alto} <= set(es_.columns) and a_est in es_.index and not es_[[bajo, alto]].loc[a_est].isna().any():
            b0 = int(anyos_est[0])
            frase0 = f"; en {b0}, de {pp(es_.loc[b0, bajo] - es_.loc[b0, alto])} puntos" if b0 != a_est and b0 in es_.index and not es_[[bajo, alto]].loc[b0].isna().any() else ""
            r.conclusion(f"En {a_est}, el paro de los jóvenes de 15-24 años en España es del {g.pct(es_.loc[a_est, bajo])} con estudios hasta la primera etapa de secundaria "
                         f"y del {g.pct(es_.loc[a_est, alto])} con educación superior: {pp(es_.loc[a_est, bajo] - es_.loc[a_est, alto])} puntos de diferencia{frase0}.")
        r.fuente(f"{a_est} (media anual)", FUENTE_EU, "Solo existe el grupo 15-24 y, por nivel educativo, solo paro; no hay datos de actividad ni de empleo.")
elif dim == "Edad":
    ORDEN_E = ["De 16 a 19 años", "De 20 a 24 años", "De 25 a 54 años", "De 55 y más años", "Total"]
    pe = ine_nacional(medida, ORDEN_E)
    if pe.empty:
        st.info("Sin datos por edad en esta carga.")
    else:
        pe = pe.assign(serie=pe.edad.map(ETIQUETA_EDAD))
        lineas_ine(pe, "serie", [ETIQUETA_EDAD[e] for e in ORDEN_E], f"Tasa de {sufijo} (%)", resaltar="Total (16 y más)", alto=340, cero=medida != "Tasa de paro")
        ult, prim = int(pe.anyo.max()), int(pe.anyo.min())
        grupos = pe[pe.edad != "Total"]
        uu = grupos[grupos.anyo == ult].set_index("edad").tasa
        d0 = grupos[grupos.anyo == prim].groupby("anyo").tasa.agg(lambda x: x.max() - x.min())
        if len(uu) > 1:
            mx, mn = uu.idxmax(), uu.idxmin()
            r.conclusion(f"En {ult}, la tasa de {sufijo} va del {g.pct(uu[mn])} en {ETIQUETA_EDAD[mn]} al {g.pct(uu[mx])} en {ETIQUETA_EDAD[mx]}: "
                         f"{pp(uu[mx] - uu[mn])} puntos de distancia, frente a {pp(d0.iloc[0])} en {prim}.")
        r.fuente(f"{prim}-{ult} (media anual)", FUENTE_INE, "Los grupos de edad son los de la EPA: 16-19, 20-24, 25-54 y 55 o más; el rango va en cada línea.")
else:
    edad_s = st.radio("Grupo de edad (EPA)", list(EDADES), format_func=EDADES.get, horizontal=True, key="edad_sexo", help=AYUDA_EDAD)
    bg = todo[(todo.territorio_id == "N00") & (todo.edad == edad_s) & (todo.indicador == medida) & todo.sexo.isin(["Hombres", "Mujeres"])].dropna(subset=["tasa"])
    if bg.empty:
        st.info("Sin datos por sexo en esta carga.")
    else:
        lineas_ine(bg, "sexo", ["Hombres", "Mujeres"], f"Tasa de {sufijo}, {EDAD_TXT[edad_s]} (%)", alto=300, cero=medida != "Tasa de paro")
        pv = bg.pivot_table(index="anyo", columns="sexo", values="tasa").dropna()
        if {"Hombres", "Mujeres"} <= set(pv.columns) and not pv.empty:
            ult, prim = int(pv.index.max()), int(pv.index.min())
            dif, dif0 = pv.loc[ult, "Mujeres"] - pv.loc[ult, "Hombres"], pv.loc[prim, "Mujeres"] - pv.loc[prim, "Hombres"]
            r.conclusion(f"En {ult}, la tasa de {sufijo} de los jóvenes de {EDAD_TXT[edad_s]} es del {g.pct(pv.loc[ult, 'Hombres'])} en los hombres y del {g.pct(pv.loc[ult, 'Mujeres'])} "
                         f"en las mujeres ({pp(dif)} puntos {'más' if dif > 0 else 'menos'} en ellas); en {prim} la diferencia era de {pp(dif0)} puntos.")
        r.fuente(f"{int(bg.anyo.min())}-{int(bg.anyo.max())} (media anual)", FUENTE_INE, f"Grupo de edad {EDAD_TXT[edad_s]}.")

# =====================================================================================================================
# 2 · ¿En qué territorios encuentran los jóvenes mayores barreras laborales?
# =====================================================================================================================
st.header("¿En qué territorios encuentran los jóvenes mayores barreras laborales?")
c1, c2 = st.columns(2)
with c1:
    vista = st.radio("Vista", ["Actividad frente a paro", "Ranking"], horizontal=True, key="vista_terr")
with c2:
    edad_t = st.radio("Grupo de edad (EPA)", list(EDADES), format_func=EDADES.get, horizontal=True, key="edad_terr", help=AYUDA_EDAD)
etq = EDAD_TXT[edad_t]
dt = todo[(todo.edad == edad_t) & (todo.sexo == "Ambos sexos")]
ccaa = dt[dt.territorio_id != "N00"].copy()
ccaa["nombre"] = ccaa.nombre.map(g.corto)
nac = dt[dt.territorio_id == "N00"].pivot_table(index="anyo", columns="indicador", values="tasa").sort_index()
if ccaa.empty or nac.empty:
    st.info("Sin datos territoriales para este grupo de edad en esta carga.")
else:
    anyos = sorted(ccaa.anyo.unique(), reverse=True)
    anyo = st.selectbox("Año", anyos, index=0, key="anyo_terr")
    tabla = ccaa[ccaa.anyo == anyo].pivot_table(index="nombre", columns="indicador", values="tasa").reset_index()
    if vista == "Actividad frente a paro":
        if not {"Tasa de actividad", "Tasa de paro"} <= set(tabla.columns) or anyo not in nac.index:
            st.info("Sin actividad y paro para este año.")
        else:
            elegida = st.selectbox("Comunidad (opcional)", ["Ninguna"] + sorted(tabla.nombre.tolist()), key="ccaa_sel",
                                   help="Al elegir una comunidad, se resalta en el gráfico y se muestran sus valores y su evolución.")
            tabla["_sel"] = tabla.nombre == elegida
            g.dispersion(tabla, "Tasa de actividad", "Tasa de paro", "nombre", ref_x=nac.loc[anyo, "Tasa de actividad"], ref_y=nac.loc[anyo, "Tasa de paro"],
                         resaltar="_sel", fmt_x=",.1f", fmt_y=",.1f", titulo_x=f"Tasa de actividad (%), {etq}", titulo_y=f"Tasa de paro (%), {etq}",
                         etiquetar_todos=True, alto=440)
            if elegida != "Ninguna":
                v = tabla[tabla.nombre == elegida].iloc[0]
                st.markdown(f"**{elegida}, {anyo}** ({etq}): actividad **{g.pct(v['Tasa de actividad'])}**, empleo **{g.pct(v['Tasa de empleo'])}**, "
                            f"paro **{g.pct(v['Tasa de paro'])}**. España: {g.pct(nac.loc[anyo, 'Tasa de actividad'])}, {g.pct(nac.loc[anyo, 'Tasa de empleo'])} "
                            f"y {g.pct(nac.loc[anyo, 'Tasa de paro'])}.")
                ev = ccaa[ccaa.nombre == elegida].dropna(subset=["tasa"])
                lineas_ine(ev, "indicador", [i for i in INDICADORES if i in set(ev.indicador)], f"% de la población de {etq}", alto=280, cero=True)
            mx, mn = tabla.loc[tabla["Tasa de paro"].idxmax()], tabla.loc[tabla["Tasa de paro"].idxmin()]
            r.conclusion(f"En {anyo}, el paro de los jóvenes de {etq} va del {g.pct(mn['Tasa de paro'])} en {mn.nombre} al {g.pct(mx['Tasa de paro'])} en {mx.nombre} "
                         f"(España: {g.pct(nac.loc[anyo, 'Tasa de paro'])}); la actividad, del {g.pct(tabla['Tasa de actividad'].min())} al {g.pct(tabla['Tasa de actividad'].max())}.")
            r.fuente(f"{anyo} (media anual)", FUENTE_INE, CAUTELA + " Las líneas discontinuas marcan la media de España: cada cuadrante describe una combinación distinta "
                     "de participación y paro, no una comunidad «buena» o «mala»; hace falta contexto (sectores, población, estacionalidad).")
    else:
        ind = st.radio("Indicador", INDICADORES, index=2, horizontal=True, key="ind_rank")
        if ind not in tabla.columns:
            st.info("Sin datos de este indicador para el año elegido.")
        else:
            t = tabla[["nombre", ind]].dropna()
            media = nac.loc[anyo, ind] if anyo in nac.index else None
            g.barras(t.sort_values(ind, ascending=False), "nombre", ind, fmt=",.1f", titulo_val=f"{ind} (%), {etq}",
                     resaltar=(t.sort_values(ind, ascending=False)[ind] > media) if media is not None else None, alto_fila=24)
            top, bajo_ = t.loc[t[ind].idxmax()], t.loc[t[ind].idxmin()]
            r.conclusion(f"En {anyo}, la {ind.lower()} de los jóvenes de {etq} va del {g.pct(bajo_[ind])} en {bajo_.nombre} al {g.pct(top[ind])} en {top.nombre}"
                         + (f" (España: {g.pct(media)})." if media is not None else "."))
            r.fuente(f"{anyo} (media anual)", FUENTE_INE, CAUTELA + (" En dorado, las comunidades por encima de la media de España." if media is not None else ""))
