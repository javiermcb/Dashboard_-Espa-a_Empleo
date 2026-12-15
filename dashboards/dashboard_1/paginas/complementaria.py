import pandas as pd
import streamlit as st

from comun import datos, graficos as g, impacto as im, relato as r

r.estilo()
st.title("NEET: información complementaria")
st.caption("Cifras de contexto y un ranking animado que no son necesarios para las dos preguntas principales. Jóvenes de 15 a 29 años que ni estudian ni trabajan (NEET), en % de la población de esa edad. Fuente: INE, "
           "Encuesta de Población Activa (indicadores de los ODS). Es la definición oficial del INE y de Eurostat: 15-29, "
           "no 16-29.")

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
act_u = ccaa_todas[ccaa_todas.anyo == ultimo].sort_values("porcentaje")
previo = nac.get(ultimo - 1)

# Eurostat (tabla opcional): población, tasa de empleo, NEET por nivel de formación y por urbanización
eu = datos.q(f"SELECT serie, anyo, sexo, categoria, valor, estado FROM fact_eurostat WHERE anyo >= {datos.DESDE}") if datos.hay("fact_eurostat") else pd.DataFrame()


def serie_eu(nombre, categoria="Total", sexo="Total"):
    """Serie anual de Eurostat (índice: año); vacía si la tabla o la serie no están en la carga."""
    if eu.empty:
        return pd.Series(dtype=float)
    f = eu[(eu.serie == nombre) & (eu.categoria == categoria) & (eu.sexo == sexo)]
    return f.set_index("anyo").valor.sort_index()


poblacion, empleo = serie_eu("poblacion_16_29"), serie_eu("tasa_empleo_15_29")

# --- cifras clave con su evolución ------------------------------------------------------------------------------
tarjetas = [dict(titulo=f"Jóvenes NEET (15-29), {ultimo}", valor=g.pct(nac[ultimo]), delta=im.delta_pp(nac[ultimo], previo), bueno=(nac[ultimo] <= previo) if previo is not None else None,
                 nota=f"frente a {ultimo - 1}", serie=nac.tolist(), desde=primero, hasta=ultimo)]
partes = []
for categoria in ("Hombres", "Mujeres"):
    if categoria in sexo and ultimo in sexo.index:
        s_ = sexo[categoria].dropna()
        p = s_.get(ultimo - 1)
        partes.append(dict(titulo=f"{categoria}, {ultimo}", valor=g.pct(s_[ultimo]), delta=im.delta_pp(s_[ultimo], p),
                           bueno=(s_[ultimo] <= p) if p is not None else None, serie=s_.tolist()))
if partes:
    tarjetas.append(dict(partes=partes))
if len(act_u) > 1:
    brecha = (act_u.porcentaje.max() - act_u.porcentaje.min())
    tarjetas.append(dict(titulo=f"Distancia entre comunidades, {ultimo}", valor=g.es(brecha, 1, " p.p."),
                         nota=f"{act_u.iloc[0].nombre} frente a {act_u.iloc[-1].nombre}",
                         serie=ccaa_todas.groupby("anyo").porcentaje.apply(lambda x: x.max() - x.min()).sort_index().tolist(), desde=primero, hasta=ultimo))
if not poblacion.empty:
    pu, pp = poblacion.index.max(), poblacion.get(poblacion.index.max() - 1)
    tarjetas.insert(0, dict(titulo=f"Población de 16 a 29 años, 1 de enero de {pu}", valor=g.es(poblacion[pu] / 1e6, 2, " M"),
                            delta=im.delta_rel(poblacion[pu], pp), nota=f"frente a {pu - 1} · {g.es(poblacion[pu])} personas",
                            serie=poblacion.tolist(), desde=int(poblacion.index.min()), hasta=int(pu)))
if not empleo.empty:
    eu_u, ep = empleo.index.max(), empleo.get(empleo.index.max() - 1)
    tarjetas.insert(1, dict(titulo=f"Tasa de empleo, 15 a 29 años, {eu_u}", valor=g.pct(empleo[eu_u]), delta=im.delta_pp(empleo[eu_u], ep),
                            bueno=None if ep is None else bool(empleo[eu_u] >= ep), nota=f"frente a {eu_u - 1}",
                            serie=empleo.tolist(), desde=int(empleo.index.min()), hasta=int(eu_u)))
im.tarjetas(tarjetas)
if not poblacion.empty or not empleo.empty:
    st.caption("Población: INE (vía Eurostat, suma de las edades de 16 a 29). Tasa de empleo: INE, EPA "
               "(vía Eurostat); Eurostat no publica el grupo 16-29, solo 15-29. Si el último año lleva la marca «d», Eurostat avisa de un cambio de definición.")

# --- recorrer los años ------------------------------------------------------------------------------------------
st.subheader("Recorre los años")
st.caption("Mueve el deslizante del gráfico: el ranking de comunidades cambia al instante. En dorado, por encima de la media de "
           "España de ese año; en marino suave, por debajo; en gris claro, la propia media.")
im.barras_anuales(ccaa_todas[["nombre", "anyo", "porcentaje"]], "nombre", "porcentaje", "anyo", ref=nac.to_dict(), fmt=",.1f",
                  titulo_val="% jóvenes NEET (15-29)")
