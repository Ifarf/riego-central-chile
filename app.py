"""
Etapa 5: aplicación web interactiva con Streamlit.

El usuario elige un cultivo, una temporada y los datos de su sistema de goteo,
y la app calcula la curva de Kc, la ETc, la lluvia efectiva, el riego bruto
y las horas de riego por día. Usa las mismas funciones de las etapas 2 y 3.

La interfaz está en inglés porque el proyecto está pensado para mostrarse en Canadá.
Los colores y la tipografía se definen en .streamlit/config.toml.

Ejecutar en el computador con:  python3 -m streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

from calcular_et0_inia import calcular_et0
from calcular_et0_inia import cargar_datos as cargar_datos_inia
from calcular_riego import intensidad_aplicacion, programa_mensual
from config import (ARCHIVO_HISTORICO, PRIMERA_TEMPORADA_HISTORICA, TEMPORADA_PRINCIPAL,
                    TEMPORADAS_INIA, ULTIMA_TEMPORADA_HISTORICA, nombre_temporada)
from kc_fao56 import curva_kc

FUENTE_INIA = "Weather station (INIA, San Jorge Los Niches)"
FUENTE_MODELO = (f"Climate model (Open-Meteo, {PRIMERA_TEMPORADA_HISTORICA}-"
                 f"{ULTIMA_TEMPORADA_HISTORICA + 1})")

# Colores de los gráficos (los mismos de .streamlit/config.toml)
VERDE = "#3A6B35"
CELESTE = "#7FB3D5"
NARANJO = "#D9822B"
URL_GITHUB = "https://github.com/Ifarf/riego-central-chile"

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
    """
    Calcula la ET0 FAO-56 directamente desde los CSV de INIA en datos_inia/
    (mismas funciones de la etapa 1b), así la app no depende de la carpeta resultados.
    """
    datos = calcular_et0(cargar_datos_inia())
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
st.set_page_config(page_title="Irrigation Planner · Central Chile", page_icon="💧",
                   layout="wide")
cultivos, sistemas = cargar_configuracion()

st.title("💧 Drip irrigation planner for central Chile")
st.markdown(
    "How much water does an orchard in Curicó need, and how long should the drip "
    "system run each day? I built this tool as an agronomist to answer those two "
    "questions with the FAO-56 method and real data from an INIA weather station. "
    "Pick a crop and a season on the left, or change the drip system to see how "
    "the schedule responds."
)
st.caption(f"By Ignacia Farias Farias · Agronomist, Universidad Católica del Maule · "
           f"[Code on GitHub]({URL_GITHUB})")

# --- Barra lateral: opciones del usuario ---
with st.sidebar:
    st.header("🌱 Your field")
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
        f"Move budbreak or sowing date (days from {cultivo['inicio']})", -30, 30, 0,
        help="Negative = earlier, positive = later.",
    )
    inicio = pd.Timestamp(f"2001-{cultivo['inicio']}") + pd.Timedelta(days=desfase)
    cultivo["inicio"] = inicio.strftime("%m-%d")

    st.header("🚿 Drip system")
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
                                float(base["eficiencia"]), 0.01,
                                help="Share of the applied water that reaches the roots."),
    }

# --- Cálculos (mismas funciones de las etapas 2 y 3) ---
if clima.empty:
    st.warning(f"There is no weather data for the {nombre_temporada(anio)} season yet. "
               "Please choose another season.")
    st.stop()

tabla = clima[["lluvia_mm"]].copy()
tabla[f"kc_{cultivo_es}"] = curva_kc(tabla.index, cultivo, anio)
tabla[f"etc_{cultivo_es}"] = tabla[f"kc_{cultivo_es}"] * clima["et0_mm"]
programa = programa_mensual(tabla, pd.Series(sistema))
intensidad = intensidad_aplicacion(sistema)

nombre_cultivo = NOMBRES_EN.get(cultivo_es, cultivo_es)
mes_pico = programa["bruta_mm"].idxmax()
volumen_total = programa["volumen_m3_ha"].sum()
horas_pico = programa.loc[mes_pico, "horas_dia"]
fuente_corta = "the INIA station" if fuente == FUENTE_INIA else "the Open-Meteo model"

# --- Resumen en palabras ---
st.subheader(f"{nombre_cultivo}, season {nombre_temporada(anio)}")
st.markdown(
    f"With weather from {fuente_corta}, this {nombre_cultivo.lower()} field needed about "
    f"**{volumen_total:,.0f} m³ of irrigation water per hectare** over the season. "
    f"The busiest month was **{mes_pico:%B %Y}**, when the drip system had to run "
    f"about **{horas_pico:.1f} hours a day**."
)

c1, c2, c3, c4 = st.columns(4)
with c1.container(border=True):
    st.metric("Crop water use (ETc)", f"{programa['etc_mm'].sum():.0f} mm",
              help="Water the crop transpires and evaporates during the season.")
with c2.container(border=True):
    st.metric("Rain the crop could use", f"{programa['lluvia_efectiva_mm'].sum():.0f} mm",
              help="Effective rainfall (USDA method), only in months when the crop is active.")
with c3.container(border=True):
    st.metric("Irrigation water", f"{volumen_total:,.0f} m³/ha",
              help="Gross irrigation, after accounting for system efficiency.")
with c4.container(border=True):
    st.metric("Peak irrigation time", f"{horas_pico:.1f} h/day",
              help=f"This drip system applies {intensidad:.2f} mm per hour.")

# --- Pestañas ---
tab_balance, tab_programa, tab_metodo = st.tabs(
    ["📊 Water balance", "🗓️ Monthly schedule", "📖 How it works"]
)

with tab_balance:
    col_izq, col_der = st.columns(2)
    with col_izq:
        st.markdown("**Crop coefficient (Kc) through the season**")
        st.caption("How much water the crop uses compared with a reference grass.")
        st.line_chart(tabla[f"kc_{cultivo_es}"].rename("Kc"), color=VERDE)
    with col_der:
        st.markdown("**Monthly water balance (mm)**")
        st.caption("What the crop needs, what the rain covers and what irrigation adds.")
        balance = programa[["etc_mm", "lluvia_efectiva_mm", "bruta_mm"]].rename(columns={
            "etc_mm": "1. Crop water use",
            "lluvia_efectiva_mm": "2. Useful rain",
            "bruta_mm": "3. Irrigation",
        })
        balance.index = balance.index.strftime("%Y-%m")
        st.bar_chart(balance, stack=False, color=[VERDE, CELESTE, NARANJO])

    st.markdown("**Hours of drip irrigation per day (monthly average)**")
    horas = programa["horas_dia"].copy()
    horas.index = horas.index.strftime("%Y-%m")
    st.bar_chart(horas.rename("Hours per day"), color=NARANJO)

with tab_programa:
    st.markdown("Month-by-month schedule for the options in the sidebar.")
    tabla_mensual = programa[[
        "etc_mm", "lluvia_mm", "lluvia_efectiva_mm", "neta_mm", "bruta_mm",
        "volumen_m3_ha", "bruta_mm_dia", "horas_dia",
    ]].rename(columns={
        "etc_mm": "Crop water use (mm)",
        "lluvia_mm": "Rain (mm)",
        "lluvia_efectiva_mm": "Useful rain (mm)",
        "neta_mm": "Net irrigation (mm)",
        "bruta_mm": "Gross irrigation (mm)",
        "volumen_m3_ha": "Volume (m³/ha)",
        "bruta_mm_dia": "Irrigation (mm/day)",
        "horas_dia": "Hours/day",
    })
    tabla_mensual.index = tabla_mensual.index.strftime("%b %Y")
    st.dataframe(tabla_mensual.round(1), width="stretch")
    st.download_button(
        "Download this schedule (CSV)",
        tabla_mensual.round(1).to_csv(index_label="Month").encode("utf-8"),
        file_name=f"irrigation_{cultivo_es.lower()}_{nombre_temporada(anio)}.csv",
        mime="text/csv",
    )

with tab_metodo:
    st.markdown(
        f"""
**1. Reference evapotranspiration (ET0).** How much water a well-watered reference grass
would lose with that day's sun, temperature, humidity and wind. I calculate it with the
FAO-56 Penman-Monteith equation; my values match the ones INIA publishes for the station
(correlation 0.998).

**2. Crop water use (ETc = Kc × ET0).** Each crop uses a different share of ET0, and that
share (Kc) changes as the canopy grows. Kc values come from FAO-56. For this crop:
{cultivo['fuente_kc']}.

**3. Useful rain.** Not all rain reaches the roots. I use the USDA Soil Conservation Service
method, the same one in FAO's CROPWAT program.

**4. Irrigation.** Irrigation = (crop water use − useful rain) ÷ system efficiency.
1 mm over one hectare is 10 m³ of water.

**5. Hours per day.** The drip system applies emitters × flow ÷ area per plant
(here {intensidad:.2f} mm/h). Dividing the daily need by that rate gives the hours.

**Keep in mind:** the calculation is monthly and does not carry soil water over from one
month to the next. Kc values and drip systems are typical values for central Chile, not
data from a specific farm. The climate model gives more ET0 than the station, mainly
because the station records very little wind.

**Data:** INIA agrometeorological network (San Jorge Los Niches station, Curicó) and
Open-Meteo. Full details and code on [GitHub]({URL_GITHUB}).
"""
    )

st.divider()
st.caption("Weather data: Red Agrometeorológica de INIA and Open-Meteo · Method: FAO-56 · "
           f"[github.com/Ifarf/riego-central-chile]({URL_GITHUB})")
