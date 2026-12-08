"""
Etapa 5: aplicación web interactiva con Streamlit.

El usuario elige un cultivo, una temporada y los datos de su sistema de goteo,
y la app calcula la curva de Kc, la ETc, la lluvia efectiva, el riego bruto
y las horas de riego por día. Usa las mismas funciones de las etapas 2 y 3.

La interfaz está en inglés porque el proyecto está pensado para mostrarse en Canadá.

Ejecutar en el computador con:  python3 -m streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from calcular_riego import intensidad_aplicacion, programa_mensual
from config import (ARCHIVO_HISTORICO, PRIMERA_TEMPORADA_HISTORICA, TEMPORADA_PRINCIPAL,
                    TEMPORADAS_INIA, ULTIMA_TEMPORADA_HISTORICA, nombre_temporada)
from kc_fao56 import curva_kc

ARCHIVO_ET0_INIA = Path("resultados") / "inia_et0_diaria.csv"
FUENTE_INIA = "INIA weather station, San Jorge Los Niches"
FUENTE_MODELO = (f"Open-Meteo model, {PRIMERA_TEMPORADA_HISTORICA}-"
                 f"{ULTIMA_TEMPORADA_HISTORICA + 1}")

NOMBRES_EN = {
    "Cerezo": "Cherry",
    "Manzano": "Apple",
    "Nogal": "Walnut",
    "Arándano": "Blueberry",
    "Maíz": "Maize (grain)",
}


# ---------------------------------------------------------------
# Carga de datos (se guarda en caché para que la app sea rápida)
# ---------------------------------------------------------------
@st.cache_data
def cargar_configuracion():
    cultivos = pd.read_csv("kc_cultivos.csv").set_index("cultivo", drop=False)
    sistemas = pd.read_csv("riego_goteo.csv").set_index("cultivo", drop=False)
    return cultivos, sistemas


@st.cache_data
def cargar_clima_inia():
    datos = pd.read_csv(ARCHIVO_ET0_INIA, parse_dates=["fecha"]).set_index("fecha")
    return datos.rename(columns={"et0_calculada": "et0_mm"})[["et0_mm", "lluvia_mm"]]


@st.cache_data
def cargar_clima_historico():
    return pd.read_csv(ARCHIVO_HISTORICO, parse_dates=["fecha"]).set_index("fecha")


def datos_de_temporada(datos, anio):
    """Recorta los datos a una temporada de julio a junio."""
    return datos.loc[f"{anio}-07-01":f"{anio + 1}-06-30"]


# ---------------------------------------------------------------
# Interfaz
# ---------------------------------------------------------------
st.set_page_config(page_title="Drip Irrigation Planner – Central Chile", layout="wide")
cultivos, sistemas = cargar_configuracion()

st.title("Drip irrigation planner for central Chile")
st.write(
    "Estimate crop water demand and drip irrigation time for five crops in Curicó, "
    "Maule Region, using the FAO-56 method. Change the crop, the season or the "
    "irrigation system in the sidebar."
)

# --- Barra lateral: opciones del usuario ---
with st.sidebar:
    st.header("Crop and season")
    cultivo_es = st.selectbox(
        "Crop", list(cultivos.index), format_func=lambda c: NOMBRES_EN.get(c, c)
    )

    fuentes = [FUENTE_INIA]
    if ARCHIVO_HISTORICO.exists():
        fuentes.append(FUENTE_MODELO)
    fuente = st.radio("Weather data", fuentes)

    if fuente == FUENTE_INIA:
        temporadas = sorted(TEMPORADAS_INIA, reverse=True)
        anio = st.selectbox("Season (July to June)", temporadas, format_func=nombre_temporada)
        clima = datos_de_temporada(cargar_clima_inia(), anio)
    else:
        anio = st.slider("Season starting in July of", PRIMERA_TEMPORADA_HISTORICA,
                         ULTIMA_TEMPORADA_HISTORICA, TEMPORADA_PRINCIPAL)
        clima = datos_de_temporada(cargar_clima_historico(), anio)

    cultivo = cultivos.loc[cultivo_es].copy()
    desfase = st.slider(
        f"Shift start date (default {cultivo['inicio']}, days)", -30, 30, 0,
        help="Move budbreak or sowing earlier (negative) or later (positive).",
    )
    inicio = pd.Timestamp(f"2001-{cultivo['inicio']}") + pd.Timedelta(days=desfase)
    cultivo["inicio"] = inicio.strftime("%m-%d")

    st.header("Drip system")
    base = sistemas.loc[cultivo_es]
    sistema = {
        "cultivo": cultivo_es,
        "entre_hilera_m": st.number_input("Row spacing (m)", 0.1, 15.0,
                                          float(base["entre_hilera_m"]), 0.05),
        "sobre_hilera_m": st.number_input("Plant spacing within row (m)", 0.05, 15.0,
                                          float(base["sobre_hilera_m"]), 0.05),
        "emisores_por_unidad": st.number_input("Emitters per plant", 1, 50,
                                               int(base["emisores_por_unidad"])),
        "caudal_emisor_lph": st.number_input("Emitter flow (L/h)", 0.1, 20.0,
                                             float(base["caudal_emisor_lph"]), 0.1),
        "eficiencia": st.slider("System efficiency", 0.60, 1.00,
                                float(base["eficiencia"]), 0.01),
    }

# --- Cálculos (mismas funciones de las etapas 2 y 3) ---
tabla = clima[["lluvia_mm"]].copy()
tabla[f"kc_{cultivo_es}"] = curva_kc(tabla.index, cultivo, anio)
tabla[f"etc_{cultivo_es}"] = tabla[f"kc_{cultivo_es}"] * clima["et0_mm"]
programa = programa_mensual(tabla, pd.Series(sistema))
intensidad = intensidad_aplicacion(sistema)

# --- Indicadores principales ---
st.subheader(f"{NOMBRES_EN.get(cultivo_es, cultivo_es)} – season {anio}-{anio + 1}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Crop ET (ETc)", f"{programa['etc_mm'].sum():.0f} mm")
c2.metric("Effective rainfall used", f"{programa['lluvia_efectiva_mm'].sum():.0f} mm")
c3.metric("Gross irrigation", f"{programa['volumen_m3_ha'].sum():,.0f} m³/ha")
c4.metric("Peak irrigation time", f"{programa['horas_dia'].max():.1f} h/day")
st.caption(f"Application rate of this drip system: {intensidad:.2f} mm/h.")

# --- Gráficos ---
col_izq, col_der = st.columns(2)
with col_izq:
    st.markdown("**Crop coefficient (Kc) curve**")
    st.line_chart(tabla[f"kc_{cultivo_es}"].rename("Kc"))
with col_der:
    st.markdown("**Monthly water balance (mm)**")
    balance = programa[["etc_mm", "lluvia_efectiva_mm", "bruta_mm"]].rename(columns={
        "etc_mm": "ETc",
        "lluvia_efectiva_mm": "Effective rain",
        "bruta_mm": "Gross irrigation",
    })
    balance.index = balance.index.strftime("%Y-%m")
    st.bar_chart(balance, stack=False)

st.markdown("**Irrigation hours per day (monthly average)**")
horas = programa["horas_dia"].copy()
horas.index = horas.index.strftime("%Y-%m")
st.bar_chart(horas.rename("Hours per day"))

# --- Tabla mensual ---
st.markdown("**Monthly irrigation schedule**")
tabla_mensual = programa[[
    "etc_mm", "lluvia_mm", "lluvia_efectiva_mm", "neta_mm", "bruta_mm",
    "volumen_m3_ha", "bruta_mm_dia", "horas_dia",
]].rename(columns={
    "etc_mm": "ETc (mm)",
    "lluvia_mm": "Rain (mm)",
    "lluvia_efectiva_mm": "Effective rain (mm)",
    "neta_mm": "Net irrigation (mm)",
    "bruta_mm": "Gross irrigation (mm)",
    "volumen_m3_ha": "Volume (m³/ha)",
    "bruta_mm_dia": "Gross (mm/day)",
    "horas_dia": "Hours/day",
})
tabla_mensual.index = tabla_mensual.index.strftime("%b %Y")
st.dataframe(tabla_mensual.round(1), width="stretch")

# --- Método y fuentes ---
with st.expander("Method and data sources"):
    st.markdown(
        f"""
- **ETc = Kc × ET0** (FAO-56). Kc values: {cultivo['fuente_kc']}.
- **Effective rainfall**: USDA Soil Conservation Service method (as in FAO CROPWAT),
  capped at monthly ETc.
- **Gross irrigation** = (ETc − effective rain) / system efficiency. 1 mm = 10 m³/ha.
- **Irrigation time** = gross mm/day ÷ application rate (emitters × flow ÷ area per plant).
- **Weather data**: INIA agrometeorological network (San Jorge Los Niches station,
  seasons {", ".join(nombre_temporada(a) for a in sorted(TEMPORADAS_INIA))};
  ET0 calculated with FAO-56 Penman-Monteith), or Open-Meteo historical model data.
  The model gives higher ET0 than the station (see the project README).
- Monthly time step, no soil water carried over between months.

Code: [github.com/Ifarf/riego-central-chile](https://github.com/Ifarf/riego-central-chile)
"""
    )
