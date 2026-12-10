import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("Formación para el empleo: dónde, en qué y cómo se forman los trabajadores")
st.caption("Formación programada por las empresas y bonificada a través de FUNDAE (Fundación Estatal para la Formación en el "
           "Empleo). «Participaciones» son los participantes formados que cuenta FUNDAE: cada curso cuenta, así que una persona que "
           "hace varios suma varias veces (no es el número de personas distintas). Los últimos años pueden revisarse cuando FUNDAE "
           "cierre sus datos. El crédito, las empresas y la relación con el mercado de trabajo están en «Información complementaria».")

if not datos.hay("fact_fundae"):
    st.info("Esta carga no incluye todavía los datos de FUNDAE (su web falla a menudo y las series se completan en cargas "
            "sucesivas).")
    st.stop()

FUENTE = "FUNDAE, series estadísticas de formación bonificada (años naturales)"
BASE = 2019  # último año antes de la pandemia, para comparar


def por_categoria(serie, medida):
    """Formato largo (anyo, categoria, valor) de una medida de una serie FUNDAE."""
    return datos.q("SELECT anyo, categoria, valor FROM fact_fundae WHERE serie = ? AND medida = ?", [serie, medida])


def reparto(serie, medida, categorias, total="Total"):
    """% de cada categoría sobre el total de SU PROPIA serie, año a año (formato largo: anyo, categoria, pct, valor)."""
    d = por_categoria(serie, medida)
    tot = d[d.categoria == total].set_index("anyo").valor
    d = d[d.categoria.isin(categorias)].copy()
    d["pct"] = d.valor / d.anyo.map(tot) * 100
    return d.dropna(subset=["pct"])


def anyos_de(*series):
    cons = ", ".join(f"'{s}'" for s in series)
    return sorted(datos.q(f"SELECT DISTINCT anyo FROM fact_fundae WHERE serie IN ({cons}) AND medida = 'Participantes'").anyo.tolist(), reverse=True)


def lista_es(items):
    return r.lista(items)


# =====================================================================================================================
# 1 · ¿Dónde se concentra la formación y en qué se forma?
# =====================================================================================================================
st.header("¿Dónde se concentra la formación y en qué se forma?")
vista1 = st.radio("Qué quieres ver", ["Dónde: comunidades autónomas", "En qué: familias y contenidos"], horizontal=True, key="vista1")

if vista1.startswith("Dónde"):
    anyos = anyos_de("30")
    if not anyos:
        st.info("Sin datos por comunidad autónoma en esta carga.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            anyo = st.selectbox("Año", anyos, index=0, key="anyo_cc")
        cc = datos.q("""SELECT f.ccaa_id AS territorio_id, t.nombre, f.valor FROM fact_fundae f
                        LEFT JOIN dim_territorio t ON t.territorio_id = f.ccaa_id
                        WHERE f.serie = '30' AND f.medida = 'Participantes' AND f.anyo = ? AND f.ccaa_id IS NOT NULL""", [anyo])
        tot_cc = datos.q("SELECT valor FROM fact_fundae WHERE serie = '30' AND medida = 'Participantes' AND anyo = ? AND categoria = 'Total'", [anyo])
        # ocupados (EPA): media de los cuatro trimestres del año, para expresar las participaciones por cada 1.000 ocupados
        ocup = pd.Series(dtype=float)
        if datos.hay("mart_ocupados_ccaa"):
            o = datos.q("""SELECT territorio_id, COUNT(*) AS n, AVG(miles_ocupados) * 1000 AS ocupados FROM mart_ocupados_ccaa
                           WHERE anyo = ? AND sexo = 'Ambos sexos' AND edad = 'Total' AND sector = 'Total' GROUP BY territorio_id""", [anyo])
            ocup = o[o.n == 4].set_index("territorio_id").ocupados
        if cc.empty or tot_cc.empty:
            st.info("Sin datos por comunidad autónoma para este año.")
        else:
            cc["pct"] = cc.valor / tot_cc.valor.iloc[0] * 100
            cc["ocupados"] = cc.territorio_id.map(ocup)
            cc["por_mil"] = cc.valor / cc.ocupados * 1000
            cc["nombre"] = cc.nombre.map(g.corto)
            hay_mil = cc.por_mil.notna().sum() >= 15
            with c2:
                medidas = ["% del total nacional"] + (["Por cada 1.000 ocupados"] if hay_mil else [])
                medida = st.radio("Medida", medidas, horizontal=True, key="medida_cc")
            col, tit = ("por_mil", "participaciones por cada 1.000 ocupados") if medida.startswith("Por cada") else ("pct", "% de las participaciones")
            fmt = ",.0f" if col == "por_mil" else ",.1f"
            d = cc.dropna(subset=[col])
            izq, der = st.columns([3, 2])
            with izq:
                g.mapa_ccaa(d, col, fmt=fmt, titulo=tit, escala=g.ESCALA)
            with der:
                g.barras(g.top(d[["nombre", col]], col, 10, "cc")[["nombre", col]], "nombre", col, fmt=fmt, titulo_val=tit, alto_fila=24)
            orden = d.sort_values(col, ascending=False)
            if col == "pct":
                tres = orden.head(3)
                r.conclusion(f"En {anyo}, {lista_es(tres.nombre)} concentran el {g.pct(tres.pct.sum())} de las participaciones en formación bonificada.")
                r.fuente(f"{anyo} (año natural)", FUENTE + ", serie por comunidad autónoma",
                         "Comunidad autónoma del participante. Valores absolutos relativos al total nacional: no están corregidos por población ni por tamaño del empleo.")
            else:
                nac = cc.valor.sum() / cc.ocupados.sum() * 1000
                alta, baja = orden.iloc[0], orden.iloc[-1]
                r.conclusion(f"En {anyo}, por cada 1.000 ocupados hubo {g.es(nac, 0)} participaciones en el conjunto de las comunidades; "
                             f"de {g.es(alta.por_mil, 0)} en {alta.nombre} a {g.es(baja.por_mil, 0)} en {baja.nombre}.")
                r.fuente(f"{anyo} (año natural; ocupados: media de los cuatro trimestres)", FUENTE + " (participaciones) e INE, EPA (ocupados)",
                         "Las participaciones no son personas: una persona con varios cursos suma varias veces. Solo aparecen las comunidades con ocupados en los cuatro trimestres.")
else:
    anyos = anyos_de("14")
    if not anyos:
        st.info("Sin datos de familias profesionales en esta carga.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            anyo = st.selectbox("Año", anyos, index=0, key="anyo_fam", help="Las familias profesionales se publican desde 2019.")
        con = datos.q("SELECT categoria, valor FROM fact_fundae WHERE serie = '13' AND medida = 'Participantes' AND anyo = ? AND categoria <> 'Total'", [anyo])
        with c2:
            vistas = ["Familias profesionales"] + (["Contenidos formativos"] if not con.empty else [])
            que = st.radio("Detalle", vistas, horizontal=True, key="que_fam")
        if que.startswith("Familias"):
            fam = datos.q("SELECT categoria, valor FROM fact_fundae WHERE serie = '14' AND medida = 'Participantes' AND anyo = ?", [anyo])
            tot = fam[fam.categoria == "Total"].valor
            fam = fam[fam.categoria != "Total"].copy()
            if tot.empty or fam.empty:
                st.info("Sin datos de familias profesionales para este año.")
            else:
                fam["pct"] = fam.valor / tot.iloc[0] * 100
                g.barras(g.top(fam[["categoria", "pct"]], "pct", 10, "fam")[["categoria", "pct"]], "categoria", "pct", fmt=",.1f", titulo_val="% de las participaciones")
                orden = fam.sort_values("pct", ascending=False)
                r.conclusion(f"En {anyo}, la familia «{orden.iloc[0].categoria}» reúne el {g.pct(orden.iloc[0].pct)} de las participaciones; "
                             f"las tres primeras suman el {g.pct(orden.head(3).pct.sum())}.")
                r.fuente(f"{anyo} (año natural)", FUENTE + ", serie por familia profesional",
                         "No hay datos de familia formativa por comunidad autónoma: las dos vistas son independientes y no permiten saber en qué se forma cada territorio.")
        else:
            g.barras(g.top(con[["categoria", "valor"]], "valor", 10, "contenidos")[["categoria", "valor"]], "categoria", "valor", fmt=",.0f", titulo_val="Participaciones en cursos")
            orden = con.sort_values("valor", ascending=False)
            r.conclusion(f"En {anyo}, el contenido formativo más frecuente es «{orden.iloc[0].categoria}» ({g.es(orden.iloc[0].valor)} participaciones).")
            r.fuente(f"{anyo} (año natural)", FUENTE + ", serie por contenido formativo",
                     "Número de participaciones, no %: no se ha comprobado si un participante cuenta en más de un contenido. La formación subvencionada para desempleados no está en estas series.")

# =====================================================================================================================
# 2 · ¿Cómo se imparte la formación y qué perfiles participan?
# =====================================================================================================================
st.header("¿Cómo se imparte la formación y qué perfiles participan?")
VISTAS2 = {
    "Modalidad": dict(serie="10", cats=["Presencial", "Teleformación", "Mixta", "A distancia"], resaltar=None,
                      nota="Modalidad de impartición. «A distancia» es la modalidad antigua; se mantiene para que la serie sume el total."),
    "Por edad": dict(serie="01", cats=["De 16 a 25", "De 26 a 35", "De 36 a 45", "De 46 a 55", "Mayores de 55"], resaltar="De 16 a 25",
                     nota="Edad del participante. Es el único grupo joven que publica FUNDAE (de 16 a 25): no hay un corte 16-29."),
    "Nivel educativo": dict(serie="04", cats=["Estudios primarios", "Estudios secundarios", "Estudios terciarios", "Otras titulaciones"], resaltar=None,
                            nota="Nivel de estudios del participante, según FUNDAE."),
}
vista2 = st.radio("Qué quieres ver", list(VISTAS2), horizontal=True, key="vista2")
cfg = VISTAS2[vista2]
d2 = reparto(cfg["serie"], "Participantes", cfg["cats"])
if d2.empty:
    st.info("Sin datos de esta vista en la carga.")
else:
    d2 = d2.assign(fecha=d2.anyo.astype(str) + "-01-01", serie=d2.categoria)
    cats = [c for c in cfg["cats"] if c in set(d2.categoria)]
    # solo se dibujan las categorías con peso (las que valen 0 en toda la serie no aportan)
    cats = [c for c in cats if d2[d2.categoria == c].pct.max() > 0.05]
    im.lineas_etiquetadas(d2[d2.categoria.isin(cats)][["fecha", "pct", "serie"]], "fecha", "pct", "serie", fmt=",.1f", titulo_y="% de las participaciones",
                          orden_series=cats, resaltar=cfg["resaltar"], alto=340, cero=True,
                          paleta=[g.MARINO, "#2f3f85", g.MARINO_SUAVE, g.MARINO_CLARO] if cfg["resaltar"] else None)
    u = int(d2.anyo.max())
    p_u = d2[d2.anyo == u].set_index("categoria").pct
    p_b = d2[d2.anyo == BASE].set_index("categoria").pct
    frase_b = lambda c: f" (en {BASE}, el {g.pct(p_b[c])})" if c in p_b.index and u != BASE else ""
    if vista2 == "Modalidad" and "Teleformación" in p_u.index and "Presencial" in p_u.index:
        r.conclusion(f"En {u}, la teleformación concentra el {g.pct(p_u['Teleformación'])} de las participaciones{frase_b('Teleformación')} y la formación "
                     f"presencial el {g.pct(p_u['Presencial'])}{frase_b('Presencial')}.")
    elif vista2 == "Por edad" and "De 16 a 25" in p_u.index:
        mayor = p_u.drop("De 16 a 25").idxmax()
        r.conclusion(f"En {u}, las participaciones de personas de 16 a 25 años son el {g.pct(p_u['De 16 a 25'])} del total{frase_b('De 16 a 25')}; "
                     f"el grupo con más peso es «{mayor}» ({g.pct(p_u[mayor])}).")
    else:
        top = p_u.sort_values(ascending=False)
        r.conclusion(f"En {u}, el grupo con más peso es «{top.index[0]}» ({g.pct(top.iloc[0])}){frase_b(top.index[0])}, seguido de «{top.index[1]}» ({g.pct(top.iloc[1])}).")
    r.fuente(f"{int(d2.anyo.min())}-{u} (años naturales)", FUENTE,
             cfg["nota"] + " Cada línea es el % sobre el total de participaciones de su serie. Modalidad, edad y nivel educativo son distribuciones distintas: "
             "no se pueden cruzar entre sí con estos datos.")
