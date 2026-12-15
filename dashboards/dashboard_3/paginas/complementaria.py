import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("Formación: información complementaria")
st.caption("Material que no responde a las tres preguntas principales del Observatorio, pero que se mantiene como contexto: crédito, empresas, tendencias y la relación con el mercado de trabajo (SEPE). Formación programada por las empresas y bonificada a través de FUNDAE (Fundación Estatal para la Formación en el "
           "Empleo). Fuente: series estadísticas de FUNDAE, años naturales. «Participantes» son los participantes formados "
           "que cuenta FUNDAE: cada curso cuenta, así que una persona que hace varios suma varias veces (no es el número de personas distintas). "
           "Los últimos años pueden revisarse cuando FUNDAE cierre sus datos.")

if not datos.hay("fact_fundae"):
    st.info("Esta carga no incluye todavía los datos de FUNDAE (su web falla a menudo y las series se completan en cargas "
            "sucesivas).")
    st.stop()


def millones(v, d=1):
    return g.es(v / 1e6, d) + " M"


def por_categoria(serie, medida):
    """Formato largo (anyo, categoria, valor) de una medida de una serie FUNDAE."""
    return datos.q(f"SELECT anyo, categoria, valor FROM fact_fundae WHERE serie = ? AND medida = ? AND anyo >= {datos.DESDE}", [serie, medida])


def total_anual(serie, medida, categoria="Total"):
    """Serie anual (índice año) de una medida, tomando la fila «Total» de la serie FUNDAE indicada."""
    d = por_categoria(serie, medida)
    return d[d.categoria == categoria].set_index("anyo").valor.sort_index()


def reparto(serie, medida, categorias, total="Total"):
    """% de cada categoría sobre el total de SU PROPIA serie, año a año (formato largo: anyo, categoria, pct, valor)."""
    d = por_categoria(serie, medida)
    tot = d[d.categoria == total].set_index("anyo").valor
    d = d[d.categoria.isin(categorias)].copy()
    d["pct"] = d.valor / d.anyo.map(tot) * 100
    return d.dropna(subset=["pct"])


def fecha(df):
    return df.assign(fecha=df.anyo.astype(str) + "-01-01")


# totales anuales: participantes y horas (serie 10, por modalidad), crédito dispuesto y empresas formadoras (serie 38)
part, horas = total_anual("10", "Participantes"), total_anual("10", "Horas de formación")
credito, empresas = total_anual("38", "Crédito dispuesto"), total_anual("38", "Empresas formadoras")
part38 = total_anual("38", "Participantes")
if part.empty:
    st.info("Sin datos de FUNDAE en esta carga.")
    st.stop()
ultimo = int(part.index.max())
BASE = 2019  # último año antes de la pandemia, para comparar

# --- cifras clave con su evolución ------------------------------------------------------------------------------
tarjetas = []
for titulo, s, fmt in (("Participaciones en cursos", part, millones), ("Crédito dispuesto", credito, lambda v: millones(v) + "€"),
                       ("Horas de formación", horas, millones), ("Empresas formadoras", empresas, lambda v: g.es(v, 0))):
    if ultimo in s.index:
        p = s.get(ultimo - 1)
        tarjetas.append(dict(titulo=f"{titulo}, {ultimo}", valor=fmt(s[ultimo]), delta=im.delta_rel(s[ultimo], p),
                             bueno=None if p is None else s[ultimo] >= p, nota=f"frente a {ultimo - 1}",
                             serie=s.tolist(), desde=int(s.index.min()), hasta=ultimo))
im.tarjetas(tarjetas)
st.caption("FUNDAE publica el crédito «dispuesto» (el que las empresas han utilizado); no hay en estas series el crédito "
           "asignado, así que no se puede calcular el crédito disponible ni el % consumido.")
anyo = int(datos.q("SELECT MAX(anyo) AS m FROM fact_fundae WHERE serie = '30'").m.iloc[0])  # último año con formación por comunidad

# --- dónde puede haber oportunidades: demandantes jóvenes, contratos y formación, por comunidad ----------------------
op = (datos.q(f"""SELECT o.fecha, o.territorio_id, t.nombre, o.demandantes, o.demandantes_menores_25, o.contratos
                  FROM mart_oportunidad_ccaa o LEFT JOIN dim_territorio t USING (territorio_id) WHERE o.fecha >= '{datos.DESDE}-01-01'""")
      if datos.hay("mart_oportunidad_ccaa") else pd.DataFrame())
if not op.empty:
    st.subheader("Demandantes, contratos y formación por comunidad")
    op["fecha"] = pd.to_datetime(op.fecha)
    ult_op = op.fecha.max()
    ventana = op[op.fecha > ult_op - pd.DateOffset(months=12)]
    dem = op[op.fecha == ult_op].set_index("territorio_id")
    contr = ventana.groupby("territorio_id").contratos.sum(min_count=1)
    form = datos.q("SELECT ccaa_id AS territorio_id, valor FROM fact_fundae WHERE serie = '30' AND medida = 'Participantes' AND anyo = ? AND ccaa_id IS NOT NULL",
                   [anyo]).set_index("territorio_id").valor
    C1, C2, C3, C4 = ("Demandantes <25", "<25 (% demandantes)", "Contratos/año por demandante", f"Formación FUNDAE {anyo}")
    ccaa_op = pd.DataFrame({"Territorio": dem.nombre.map(g.corto), C1: dem.demandantes_menores_25, C2: dem.demandantes_menores_25 / dem.demandantes * 100,
                            C3: contr.reindex(dem.index) / dem.demandantes, C4: form.reindex(dem.index)}).dropna(subset=[C1, C2])
    total = pd.DataFrame([{"Territorio": "España", C1: dem.demandantes_menores_25.sum(), C2: dem.demandantes_menores_25.sum() / dem.demandantes.sum() * 100,
                           C3: contr.sum() / dem.demandantes.sum(), C4: form.reindex(dem.index).sum(min_count=1)}])
    tabla_op = pd.concat([total, ccaa_op.sort_values(C1, ascending=False)], ignore_index=True)
    st.dataframe(g.tabla_semaforo(tabla_op, "Territorio", "España", sin_calor=(C1, C2, C3, C4),
                                  formatos={C1: lambda v: g.es(v), C3: lambda v: g.es(v, 2), C4: lambda v: g.es(v)}),
                 hide_index=True, width="stretch", height=min(35 * (len(tabla_op) + 1) + 3, 780))
    st.caption("En gris, el total de España. Son cifras para comparar territorios, no una clasificación de «oportunidad»: los contratos son "
               "episodios, no personas (una persona puede firmar varios, y en comunidades con mucha estacionalidad hay muchos contratos cortos), y los "
               "demandantes incluyen a quien ya trabaja y busca cambiar. "
               f"Demandantes: SEPE, {ult_op.strftime('%m/%Y')}; contratos: suma de los últimos 12 meses del SEPE; participaciones: FUNDAE {anyo}, comunidad del participante "
               "(no son los mismos periodos). Los demandantes menores de 25 son los de la estadística del SEPE por municipio, que no da el nivel de estudios. "
               "Las series de FUNDAE que usamos son de formación bonificada y permisos: no hemos cargado la formación subvencionada para desempleados, "
               "así que la columna de formación no mide lo que reciben los demandantes. Los valores que el SEPE oculta por secreto estadístico (menos de 5) no se suman.")

# --- nivel de estudios de los parados registrados (SEPE, nacional) --------------------------------------------------
nf = (datos.q(f"SELECT fecha, nivel, hombres, mujeres, total FROM fact_sepe_demandantes_nivel WHERE nivel NOT ILIKE 'total%' AND fecha >= '{datos.DESDE}-01-01'")
      if datos.hay("fact_sepe_demandantes_nivel") else pd.DataFrame())
if not nf.empty:
    st.subheader("Nivel de estudios de las personas paradas")
    nf["fecha"] = pd.to_datetime(nf.fecha)
    mes_nf = nf.fecha.max()
    ult_nf = nf[(nf.fecha == mes_nf) & (nf.nivel != "Indeterminado")]
    ORDEN_NF = ult_nf.nivel.tolist()
    por_sexo = pd.concat([(ult_nf.hombres / ult_nf.hombres.sum() * 100).rename("pct").to_frame().assign(nivel=ult_nf.nivel, sexo="Hombres"),
                          (ult_nf.mujeres / ult_nf.mujeres.sum() * 100).rename("pct").to_frame().assign(nivel=ult_nf.nivel, sexo="Mujeres")])
    g.barras_grupo(por_sexo, "nivel", "sexo", "pct", fmt=",.1f", orden_series=["Hombres", "Mujeres"], orden_cat=ORDEN_NF,
                   titulo_val="% de las personas paradas de cada sexo", alto_fila=56)
    basico = ult_nf[ult_nf.nivel.str.startswith(("Estudios primarios", "Educación secundaria"))].total.sum() / ult_nf.total.sum() * 100
    univ = ult_nf[ult_nf.nivel == "Universitario"].total.sum() / ult_nf.total.sum() * 100
    st.caption(f"Parados registrados en el SEPE, {mes_nf.strftime('%m/%Y')} ({g.es(ult_nf.total.sum())} personas): el {g.pct(basico)} tiene como máximo la ESO y "
               f"el {g.pct(univ)}, estudios universitarios. Cada barra es el % sobre el total de su sexo. Es el conjunto de las personas paradas registradas, "
               "a nivel nacional: el SEPE no publica este dato por edad ni por comunidad (para los jóvenes, ver el paro por estudios del Dashboard 2). "
               "No se muestra el grupo «Indeterminado» (menos del 0,1 %). Es paro registrado en el SEPE (personas inscritas como demandantes parados), "
               "que no coincide con el paro de la EPA del Dashboard 2, una encuesta con otra definición: no se pueden comparar cifras entre ambos."
               + (" Solo hay un mes cargado: es una foto, no una tendencia." if nf.fecha.nunique() == 1 else ""))
    if nf.fecha.nunique() >= 2:
        evo_nf = nf[nf.nivel != "Indeterminado"][["fecha", "nivel", "total"]]
        st.markdown("**Parados registrados por nivel de estudios, mes a mes**")
        g.lineas(evo_nf, "fecha", "total", serie="nivel", fmt=",.0f", titulo_y="personas paradas")
        st.caption(f"Solo hay {nf.fecha.nunique()} meses cargados ({nf.fecha.min().strftime('%m/%Y')} a {nf.fecha.max().strftime('%m/%Y')}): es una tendencia muy corta, "
                   "con la estacionalidad del paro registrado.")

# --- contratos frente a parados, por nivel de estudios (SEPE, nacional) ----------------------------------------
cn = (datos.q(f"SELECT fecha, nivel, indefinidos, temporales, total FROM fact_sepe_contratos_nivel WHERE nivel NOT ILIKE 'total%' AND fecha >= '{datos.DESDE}-01-01'")
      if datos.hay("fact_sepe_contratos_nivel") else pd.DataFrame())
if not nf.empty and not cn.empty:
    cn["fecha"] = pd.to_datetime(cn.fecha)
    mes_c = min(cn.fecha.max(), nf.fecha.max())  # último mes con las dos fuentes
    dn = nf[(nf.fecha == mes_c) & (nf.nivel != "Indeterminado")].set_index("nivel")
    ct = cn[(cn.fecha == mes_c) & (cn.nivel != "Indeterminado")].set_index("nivel")
    niv = [n for n in dn.index if n in ct.index]
    if niv:
        st.subheader("Qué nivel de estudios encuentra empleo")
        cruce = pd.DataFrame({"nivel": niv, "por_100": [ct.total[n] / dn.total[n] * 100 for n in niv],
                              "indef": [ct.indefinidos[n] / ct.total[n] * 100 for n in niv]})
        izq, der = st.columns(2)
        with izq:
            st.markdown("**Contratos del mes por cada 100 parados**")
            g.barras(cruce, "nivel", "por_100", fmt=",.0f", orden_cat=niv, titulo_val="contratos / 100 parados", alto_fila=32)
        with der:
            st.markdown("**% de contratos indefinidos**")
            g.barras(cruce, "nivel", "indef", fmt=",.0f", orden_cat=niv, titulo_val="% indefinidos", alto_fila=32)
        meses_c = sorted(set(nf.fecha) & set(cn.fecha))
        if len(meses_c) >= 2:
            evo_c = pd.DataFrame([{"fecha": m, "nivel": n, "por_100": cn[(cn.fecha == m) & (cn.nivel == n)].total.sum() / nf[(nf.fecha == m) & (nf.nivel == n)].total.sum() * 100}
                                  for m in meses_c for n in niv if nf[(nf.fecha == m) & (nf.nivel == n)].total.sum() > 0])
            st.markdown("**Contratos del mes por cada 100 parados, mes a mes**")
            g.lineas(evo_c, "fecha", "por_100", serie="nivel", fmt=",.0f", titulo_y="contratos / 100 parados")
        alto_, bajo_ = cruce.sort_values("por_100").iloc[[-1, 0]].nivel.tolist()
        st.caption(f"SEPE, {mes_c.strftime('%m/%Y')}, a nivel nacional. Compara los contratos registrados en el mes con los parados registrados ese mes, "
                   f"por nivel de estudios: {alto_} es el nivel con más contratos por parado y {bajo_} el que menos. Un contrato no es una persona "
                   "(una persona puede firmar varios), y el SEPE no publica este cruce por edad ni por comunidad. Las barras son del último mes; hay pocos meses y los contratos tienen estacionalidad: no se lee como tendencia. No se muestra el grupo «Indeterminado».")

# --- tendencias: base 100 ---------------------------------------------------------------------------------------
st.subheader("Tendencias y evolución")
st.markdown(f"**Participantes, horas, crédito y empresas, con {BASE} = 100**")
indices = {"Participantes": part, "Horas": horas, "Crédito dispuesto": credito, "Empresas formadoras": empresas}
ev = pd.concat([(s / s[BASE] * 100).rename("indice").reset_index().assign(serie=n) for n, s in indices.items() if BASE in s.index], ignore_index=True)
ev = fecha(ev[ev.anyo >= BASE])
im.lineas_etiquetadas(ev, "fecha", "indice", "serie", fmt=",.0f", titulo_y=f"Índice ({BASE} = 100)", orden_series=[n for n in indices if n in set(ev.serie)])
st.caption("La caída de 2020 coincide con la pandemia; el salto de horas de 2023 a 2024 es de la propia serie de "
           "FUNDAE (no se ha investigado su causa).")
medida = st.radio(f"Serie desde {datos.DESDE}", list(indices), horizontal=True)
im.area_gradiente(fecha(indices[medida].rename("valor").reset_index()), "fecha", "valor", fmt=",.0f", titulo_y=medida)

# --- empresas: pymes frente a grandes ---------------------------------------------------------------------------
st.subheader("Empresas: quién forma y quién gasta el crédito")
TAM = ["De 1 a 9", "De 10 a 49", "De 50 a 249", "Más de 249"]
em, cr = reparto("38", "Empresas formadoras", TAM), reparto("38", "Crédito dispuesto", TAM)
if not em.empty and not cr.empty:
    ult_t = int(min(em.anyo.max(), cr.anyo.max()))
    ambos = pd.concat([em[em.anyo == ult_t].assign(serie="% de las empresas formadoras"), cr[cr.anyo == ult_t].assign(serie="% del crédito dispuesto")])
    g.barras_grupo(ambos.rename(columns={"categoria": "tamaño"}), "tamaño", "serie", "pct", fmt=",.1f", orden_series=["% de las empresas formadoras", "% del crédito dispuesto"],
                   titulo_val=f"%, {ult_t}", orden_cat=TAM, alto_fila=78)
    micro, grande = em[(em.anyo == ult_t) & (em.categoria == TAM[0])].pct, em[(em.anyo == ult_t) & (em.categoria == TAM[-1])].pct
    cmi, cgr = cr[(cr.anyo == ult_t) & (cr.categoria == TAM[0])].pct, cr[(cr.anyo == ult_t) & (cr.categoria == TAM[-1])].pct
    if not (micro.empty or grande.empty or cmi.empty or cgr.empty):
        st.caption(f"En {ult_t}, las empresas de 1 a 9 trabajadores son el {g.pct(micro.iloc[0])} de las que forman y se llevan el {g.pct(cmi.iloc[0])} del "
                   f"crédito dispuesto; las de más de 249 son el {g.pct(grande.iloc[0])} y utilizan el {g.pct(cgr.iloc[0])}.")
