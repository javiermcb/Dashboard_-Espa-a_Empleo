import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("Generación en pausa: jóvenes que ni estudian ni trabajan (NEET)")
st.caption("Jóvenes de 15 a 29 años que ni estudian ni trabajan (NEET), en % de la población de esa edad. Es la definición oficial del INE y de "
           "Eurostat: 15-29, no 16-29. Las cifras de contexto y el ranking animado están en «Información complementaria».")

if not datos.hay("mart_neet"):
    st.info("Esta carga no incluye todavía los datos de NEET.")
    st.stop()

d = datos.q(f"""SELECT n.anyo, n.territorio_id, t.nombre, n.desglose, n.categoria, n.grupo_edad, n.porcentaje
                FROM mart_neet n LEFT JOIN dim_territorio t USING (territorio_id) WHERE n.anyo >= {datos.DESDE}""")
d15 = d[d.grupo_edad == "15-29"]
if d15.empty:
    st.info("Sin datos de NEET en esta carga.")
    st.stop()
ultimo = int(d15.anyo.max())
primero = int(d15.anyo.min())
nac = d15[(d15.desglose == "Comunidad autónoma") & (d15.territorio_id == "N00")].set_index("anyo").porcentaje.sort_index()
sexo = d15[d15.desglose == "Sexo"].pivot_table(index="anyo", columns="categoria", values="porcentaje").sort_index()
nacion = d15[d15.desglose == "Nacionalidad"].pivot_table(index="anyo", columns="categoria", values="porcentaje").sort_index()
ccaa_todas = d15[(d15.desglose == "Comunidad autónoma") & (d15.territorio_id != "N00")].copy()
ccaa_todas["nombre"] = ccaa_todas.nombre.map(g.corto)

# Eurostat (tabla opcional): NEET por nivel de formación y por urbanización
eu = datos.q(f"SELECT serie, anyo, sexo, categoria, valor, estado FROM fact_eurostat WHERE anyo >= {datos.DESDE}") if datos.hay("fact_eurostat") else pd.DataFrame()

FUENTE_INE = "INE, Encuesta de Población Activa (indicadores de los ODS)"
FUENTE_EU = "Eurostat, a partir de la EPA"
CAUTELA = "Son datos de una encuesta: en las comunidades pequeñas las diferencias de pocos puntos pueden deberse al azar de la muestra."


def lineas(df_ancho, orden, resaltar=None, alto=320):
    """Líneas de una tabla ancha (índice: año; columnas: series) en % de jóvenes NEET."""
    largo = df_ancho[orden].reset_index().melt(id_vars="anyo", var_name="serie", value_name="porcentaje").dropna()
    largo["fecha"] = largo.anyo.astype(str) + "-01-01"
    im.lineas_etiquetadas(largo[["fecha", "porcentaje", "serie"]], "fecha", "porcentaje", "serie", fmt=",.1f", titulo_y="% jóvenes NEET (15-29)",
                          orden_series=orden, resaltar=resaltar, alto=alto)


def extremos(fila):
    """(categoría más alta, categoría más baja) de una fila de una tabla ancha."""
    return fila.idxmax(), fila.idxmin()


# =====================================================================================================================
# 1 · ¿Quiénes son los jóvenes NEET y cómo evoluciona su situación?
# =====================================================================================================================
st.header("¿Quiénes son los jóvenes NEET y cómo evoluciona su situación?")
PERFILES = ["Total nacional", "Sexo", "Nacionalidad", "Nivel educativo", "Entorno"]
perfil = st.radio("Perfil", PERFILES, horizontal=True, key="perfil")

if perfil == "Total nacional":
    lineas(pd.DataFrame({"Total": nac}), ["Total"], resaltar="Total")
    mx = nac.idxmax()
    cambio = nac[ultimo] - nac[primero]
    r.conclusion(f"La tasa NEET de 15 a 29 años pasó del {g.pct(nac[primero])} en {primero} al {g.pct(nac[ultimo])} en {ultimo} "
                 f"({'bajada' if cambio < 0 else 'subida'} de {g.es(abs(cambio), 1)} puntos); el máximo de la serie fue en {mx} ({g.pct(nac[mx])}).")
    r.fuente(f"{primero}-{ultimo} (media anual)", FUENTE_INE)
elif perfil == "Sexo":
    cols = [c for c in ("Total", "Hombres", "Mujeres") if c in sexo]
    lineas(sexo, cols, resaltar="Total" if "Total" in cols else None)
    if {"Hombres", "Mujeres"} <= set(sexo.columns) and ultimo in sexo.index:
        dif = (sexo.Mujeres - sexo.Hombres).dropna()
        r.conclusion(f"En {ultimo}, la tasa NEET es del {g.pct(sexo.Hombres[ultimo])} en los hombres y del {g.pct(sexo.Mujeres[ultimo])} en las mujeres: "
                     f"una diferencia de {g.es(abs(dif[ultimo]), 1)} puntos, frente a {g.es(abs(dif[dif.index.min()]), 1)} en {int(dif.index.min())}.")
    r.fuente(f"{primero}-{ultimo} (media anual)", FUENTE_INE, "Grupo de edad 15-29 en todas las series.")
elif perfil == "Nacionalidad":
    if nacion.empty:
        st.info("Esta carga no incluye todavía la tasa de NEET por nacionalidad.")
    else:
        cols = list(nacion.columns)
        lineas(nacion, cols, alto=320)
        if ultimo in nacion.index and nacion.loc[ultimo].notna().all():
            mx, mn = extremos(nacion.loc[ultimo])
            r.conclusion(f"En {ultimo}, la tasa NEET más alta es la de «{mx}» ({g.pct(nacion.loc[ultimo, mx])}) y la más baja la de «{mn}» ({g.pct(nacion.loc[ultimo, mn])}).")
        r.fuente(f"{primero}-{ultimo} (media anual)", FUENTE_INE, "Los grupos de población extranjera tienen muestras más pequeñas: conviene leer sus diferencias con cautela.")
elif perfil == "Nivel educativo":
    NIVELES = ["Primaria y primera etapa de secundaria", "Segunda etapa de secundaria y postsecundaria", "Educación superior"]
    CORTO = {NIVELES[0]: "Hasta 1.ª etapa de secundaria", NIVELES[1]: "2.ª etapa de secundaria", NIVELES[2]: "Educación superior"}
    tasa_n = eu[eu.serie == "neet_nivel"].pivot_table(index="anyo", columns="categoria", values="valor") if not eu.empty else pd.DataFrame()
    pob_n = eu[eu.serie == "poblacion_nivel"].pivot_table(index="anyo", columns="categoria", values="valor") if not eu.empty else pd.DataFrame()
    comunes = [a for a in tasa_n.index if a in pob_n.index and set(NIVELES) <= set(tasa_n.columns) and set(NIVELES) <= set(pob_n.columns)]
    if not comunes:
        st.info("Esta carga no incluye todavía el nivel de formación de los NEET.")
    else:
        a_n = st.select_slider("Año", options=sorted(comunes), value=max(comunes), key="anyo_nivel")
        neet = pd.Series({n: tasa_n.loc[a_n, n] / 100 * pob_n.loc[a_n, n] for n in NIVELES})
        nivel = pd.DataFrame({"nivel": [CORTO[n] for n in NIVELES], "pct": (neet / neet.sum() * 100).values})
        g.barras(nivel, "nivel", "pct", fmt=",.1f", titulo_val="% de los jóvenes NEET (15-29)", orden_cat=nivel.nivel.tolist(), alto_fila=30)
        top = nivel.sort_values("pct", ascending=False).iloc[0]
        r.conclusion(f"En {a_n}, entre los jóvenes NEET de 15 a 29 años el grupo más numeroso es el de «{top.nivel}» ({g.pct(top.pct)}); "
                     f"en total, unos {g.es(neet.sum() / 1e3, 0)} mil jóvenes.")
        r.fuente(f"{a_n} (media anual; desde {min(comunes)})", FUENTE_EU + " (solo España)",
                 "Es un reparto de los NEET (composición), no la tasa NEET de cada nivel: se calcula como la tasa NEET de cada nivel por la población de 15-29 de ese nivel. "
                 "Eurostat no publica este reparto directamente.")
else:
    urb = eu[eu.serie == "neet_urbanizacion"] if not eu.empty else pd.DataFrame()
    if urb.empty:
        st.info("Esta carga no incluye todavía la tasa de NEET por entorno.")
    else:
        ancho = urb.pivot_table(index="anyo", columns="categoria", values="valor").sort_index()
        orden = [o for o in ("Ciudades", "Pueblos y periferias", "Zonas rurales") if o in ancho]
        lineas(ancho, orden)
        uu = int(ancho.index.max())
        mx, mn = extremos(ancho.loc[uu, orden])
        r.conclusion(f"En {uu}, la tasa NEET más alta es la de «{mx}» ({g.pct(ancho.loc[uu, mx])}) y la más baja la de «{mn}» ({g.pct(ancho.loc[uu, mn])}).")
        r.fuente(f"{int(ancho.index.min())}-{uu} (media anual)", FUENTE_EU + " (solo España)",
                 "Son tasas dentro de cada entorno, no un reparto: no indican cuántos jóvenes NEET viven en cada uno.")

# =====================================================================================================================
# 2 · ¿Dónde es mayor la desconexión juvenil y qué territorios han mejorado?
# =====================================================================================================================
st.header("¿Dónde es mayor la desconexión juvenil y qué territorios han mejorado?")
c1, c2 = st.columns(2)
with c1:
    medida = st.radio("Medida", ["Tasa", "Evolución"], horizontal=True, key="medida_terr")
with c2:
    vista = st.radio("Vista", ["Ranking", "Mapa"] if medida == "Tasa" else ["Cambio entre dos años", "Año a año"], horizontal=True, key=f"vista_terr_{medida}")
anyos = sorted(ccaa_todas.anyo.unique(), reverse=True)

if medida == "Tasa":
    anyo = st.selectbox("Año", anyos, index=0, key="anyo_terr")
    act = ccaa_todas[ccaa_todas.anyo == anyo].copy()
    media = nac.get(anyo)
    if vista == "Mapa":
        g.mapa_ccaa(act, "porcentaje", fmt=",.1f", titulo="% jóvenes NEET (15-29)", escala=g.ESCALA)
    elif media is not None:
        dv = act[["nombre", "porcentaje"]].assign(diferencia=act.porcentaje - media)
        im.divergentes(dv, "nombre", "diferencia", media, fmt="+.1f", titulo=f"Puntos respecto a la media nacional ({g.pct(media)})")
    ordenado = act.sort_values("porcentaje")
    if len(ordenado) > 1:
        alto_, bajo_ = ordenado.iloc[-1], ordenado.iloc[0]
        r.conclusion(f"En {anyo}, la tasa NEET va del {g.pct(bajo_.porcentaje)} en {bajo_.nombre} al {g.pct(alto_.porcentaje)} en {alto_.nombre}"
                     + (f" (media nacional: {g.pct(media)})." if media is not None else "."))
    r.fuente(f"{anyo} (media anual)", FUENTE_INE, CAUTELA + (" En dorado, las comunidades por encima de la media nacional." if vista == "Ranking" else ""))
else:
    antes = [a for a in sorted(ccaa_todas.anyo.unique()) if a < ultimo]
    if vista == "Cambio entre dos años":
        base_a = st.select_slider("Comparar con el año", options=antes, value=primero, key="base_terr")
        act_u = ccaa_todas[ccaa_todas.anyo == ultimo]
        dumb = (ccaa_todas[ccaa_todas.anyo == base_a][["nombre", "porcentaje"]].rename(columns={"porcentaje": "antes"})
                .merge(act_u[["nombre", "porcentaje"]].rename(columns={"porcentaje": "ahora"}), on="nombre"))
        im.mancuernas(dumb, "nombre", "antes", "ahora", base_a, ultimo, titulo="% jóvenes NEET (15-29)")
        if not dumb.empty:
            cam = dumb.assign(c=dumb.ahora - dumb.antes).sort_values("c")
            mas, menos = cam.iloc[0], cam.iloc[-1]
            r.conclusion(f"Entre {base_a} y {ultimo}, la mayor bajada es la de {mas.nombre} ({g.es(mas.c, 1)} puntos); "
                         f"{'la bajada más pequeña' if menos.c < 0 else 'la mayor subida'} es la de {menos.nombre} ({g.es(menos.c, 1)} puntos).")
        r.fuente(f"{base_a} y {ultimo} (media anual)", FUENTE_INE, CAUTELA)
    else:
        calor = ccaa_todas.copy()
        orden = ccaa_todas[ccaa_todas.anyo == ultimo].sort_values("porcentaje", ascending=False).nombre.tolist()
        g.mapa_calor(calor, "nombre", "anyo", "porcentaje", fmt=",.1f", orden_filas=orden, titulo="% jóvenes NEET (15-29)", escala=g.ESCALA)
        r.conclusion(f"Las comunidades están ordenadas por su tasa NEET en {ultimo}; cada celda es la tasa de un año. "
                     f"La distancia entre la más alta y la más baja era de {g.es(ccaa_todas[ccaa_todas.anyo == primero].porcentaje.agg(lambda x: x.max() - x.min()), 1)} puntos en {primero} "
                     f"y de {g.es(ccaa_todas[ccaa_todas.anyo == ultimo].porcentaje.agg(lambda x: x.max() - x.min()), 1)} en {ultimo}.")
        r.fuente(f"{primero}-{ultimo} (media anual)", FUENTE_INE, CAUTELA + " Cuanto más oscuro, mayor la tasa; no es una clasificación de comunidades buenas o malas.")
