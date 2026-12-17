"""
Etapa 5: aplicación web interactiva con Streamlit, en inglés y en español.

El usuario elige un cultivo, una temporada y los datos de su sistema de goteo,
y la app calcula la curva de Kc, la ETc, la lluvia efectiva, el riego bruto
y las horas de riego por día. Usa las mismas funciones de las etapas 2 y 3.

Idioma: se elige arriba en la barra lateral. Todos los textos están en el
diccionario TEXTOS (más abajo). Para abrir la app directo en español se puede
compartir el link con ?lang=es al final, por ejemplo:
    https://irrigation-chile.streamlit.app/?lang=es

Los colores y la tipografía se definen en .streamlit/config.toml.

Ejecutar en el computador con:  python3 -m streamlit run app.py
"""

import altair as alt
import pandas as pd
import streamlit as st

from calcular_et0_inia import calcular_et0
from calcular_et0_inia import cargar_datos as cargar_datos_inia
from calcular_riego import intensidad_aplicacion, programa_mensual
from config import (ARCHIVO_HISTORICO, ESTACION_PRINCIPAL, PRIMERA_TEMPORADA_HISTORICA,
                    SUELO_POR_DEFECTO, TEMPORADA_PRINCIPAL, cargar_estaciones, temporada_de,
                    TEMPORADAS_INIA, ULTIMA_TEMPORADA_HISTORICA, nombre_temporada)
from balance_suelo import agua_total_disponible, resumen_simulacion, simular_temporada
from kc_fao56 import curva_kc
from pronostico import (corregir_et0, descargar_et0_modelo, descargar_pronostico,
                        factores_correccion_et0,
                        plan_semanal, proximo_riego)

# Colores de los gráficos (los mismos de .streamlit/config.toml)
VERDE = "#3A6B35"
CELESTE = "#7FB3D5"
NARANJO = "#D9822B"
URL_GITHUB = "https://github.com/Ifarf/riego-central-chile"
PERIODO_MODELO = f"{PRIMERA_TEMPORADA_HISTORICA}-{ULTIMA_TEMPORADA_HISTORICA + 1}"

# ---------------------------------------------------------------
# Textos en los dos idiomas
# ---------------------------------------------------------------
IDIOMAS = {"en": "English", "es": "Español"}

TEXTOS = {
    "en": {
        "titulo_pagina": "Irrigation Planner · Central Chile",
        "titulo": "💧 Drip irrigation planner for central Chile",
        "intro": (
            "How much water does an orchard in central Chile need, and how long should "
            "the drip system run each day? I built this tool as an agronomist to answer those "
            "two questions with the FAO-56 method and real data from INIA weather stations. "
            "Pick the station closest to your field, a crop and a season on the left, or "
            "change the drip system to see how the schedule responds."
        ),
        "autora": "By Ignacia Farias Farias · Agronomist, Universidad Católica del Maule",
        "codigo": "Code on GitHub",
        "tu_campo": "🌱 Your field",
        "cultivo": "Crop",
        "datos_clima": "Weather data",
        "estacion": "INIA weather station",
        "estacion_ayuda": "Pick the station closest to your field. Stations are listed from north to south.",
        "fuente_inia": "Weather station (INIA, {estacion})",
        "fuente_modelo": f"Climate model (Open-Meteo, {PERIODO_MODELO})",
        "temporada": "Season (July to June)",
        "temporada_desde": "Season starting in July of",
        "mover_fecha": "Move budbreak or sowing date (days from {fecha})",
        "mover_fecha_ayuda": "Negative = earlier, positive = later.",
        "sistema": "🚿 Drip system",
        "entre_hilera": "Row spacing (m)",
        "sobre_hilera": "Plant spacing within row (m)",
        "emisores": "Emitters per plant",
        "caudal": "Emitter flow (L/h)",
        "eficiencia": "System efficiency",
        "eficiencia_ayuda": "Share of the applied water that reaches the roots.",
        "sin_datos": "There is no weather data for the {temporada} season yet. "
                     "Please choose another season.",
        "subtitulo": "{cultivo}, season {temporada}",
        "fuente_corta_inia": "the INIA station",
        "fuente_corta_modelo": "the Open-Meteo model",
        "resumen": (
            "With weather from {fuente}, this {cultivo} field needed about "
            "**{volumen} m³ of irrigation water per hectare** over the season. "
            "The busiest month was **{mes}**, when the drip system had to run "
            "about **{horas} hours a day**."
        ),
        "m_etc": "Crop water use (ETc)",
        "m_etc_ayuda": "Water the crop transpires and evaporates during the season.",
        "m_lluvia": "Rain the crop could use",
        "m_lluvia_ayuda": "Effective rainfall (USDA method), only in months when the crop is active.",
        "m_riego": "Irrigation water",
        "m_riego_ayuda": "Gross irrigation, after accounting for system efficiency.",
        "m_horas": "Peak irrigation time",
        "m_horas_ayuda": "This drip system applies {intensidad} mm per hour.",
        "unidad_horas": "h/day",
        "tab_balance": "📊 Water balance",
        "tab_programa": "🗓️ Monthly schedule",
        "tab_metodo": "📖 How it works",
        "tab_diario": "💧 Daily schedule",
        "tab_semana": "🔮 Next 7 days",
        "semana_intro": (
            "A plan for this week, for a field like yours near the INIA {estacion} station. "
            "Tell the app when you last irrigated; from there it follows the soil with the "
            "weather of the past days and the 7-day forecast, and tells you which day to irrigate."
        ),
        "ultimo_riego": "Last irrigation (the soil was refilled that day)",
        "sin_pronostico": "The weather forecast could not be loaded right now. Please try again in a few minutes.",
        "s_proximo": "Next irrigation",
        "s_hoy": "Today",
        "s_ninguno": "Not this week",
        "s_horas": "Irrigation time",
        "s_lluvia": "Rain forecast (7 days)",
        "s_et0": "Reference ET0 (7 days)",
        "s_et0_ayuda": "Forecast ET0 corrected with the INIA station (factor {factor} for this month).",
        "s_grafico": "Water available to the roots (mm)",
        "s_grafico_nota": "From your last irrigation to the end of the forecast. Irrigate when the blue line drops to the red dashed line.",
        "s_tabla": "Plan for the week",
        "s_col": {"dia": "Day", "tmax": "Max temp (°C)", "lluvia": "Rain (mm)",
                  "prob": "Rain chance (%)", "etc": "Crop use (mm)", "accion": "What to do",
                  "horas": "Hours"},
        "accion_regar": "💧 Irrigate",
        "accion_esperar": "🌧️ Wait for the rain",
        "accion_nada": "—",
        "s_nota": (
            "Weather: Open-Meteo forecast at the INIA {estacion} station. The model ET0 is multiplied by a "
            "monthly factor (station / model) from the seasons with data from both. If rain is likely "
            "tomorrow (60% or more), it would refill at least half of the water used, and the soil can wait "
            "one more day without stress, the irrigation is postponed so the soil can store that rain. A long irrigation can be split into daily pulses until "
            "the next one. Forecasts change: check again every day."
        ),
        "dias_semana": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "suelo_titulo": "🟫 Soil",
        "suelo": "Soil type",
        "umbral": "Irrigate when this share of easily available water is used",
        "umbral_ayuda": "Lower = more frequent, smaller irrigations. 1.0 = wait until the crop is about to be stressed.",
        "diario_intro": (
            "This schedule follows the soil day by day (FAO-56, chapter 8). The soil keeps the "
            "water left by winter rain, the crop uses it, and the drip system refills it when "
            "it reaches the threshold you chose. That tells you **when** to irrigate, not only how much."
        ),
        "d_riegos": "Irrigations in the season",
        "d_primer": "First irrigation",
        "d_volumen": "Total irrigation",
        "d_volumen_ayuda": "Gross water with the daily soil balance. The monthly method gives {mensual} m³/ha.",
        "d_intervalo": "Shortest interval",
        "d_dias": "days",
        "d_grafico": "Water available to the roots (mm)",
        "d_grafico_nota": "When the blue line drops to the red dashed line, it is time to irrigate.",
        "serie_agua": "Water available",
        "serie_umbral": "Irrigation threshold",
        "tt_fecha": "Date",
        "tt_serie": "Series",
        "d_tabla": "Irrigation calendar",
        "d_col_fecha": "Date",
        "d_columnas": {
            "riego_neto_mm": "Net (mm)",
            "riego_bruto_mm": "Gross (mm)",
            "horas_riego": "Hours",
        },
        "d_nota": (
            "Assumptions: soil from FAO-56 Table 19, roots and depletion fraction from FAO-56 "
            "Table 22, and {fw:.0%} of the soil wetted by the drip system. The soil starts at field "
            "capacity on 1 July. Long irrigations can be split into daily pulses."
        ),
        "suelos": {
            "Arenoso": "Sand", "Arenoso franco": "Loamy sand", "Franco arenoso": "Sandy loam",
            "Franco": "Loam", "Franco limoso": "Silt loam",
            "Franco arcillo limoso": "Silty clay loam", "Arcilloso": "Clay",
        },
        "kc_titulo": "Crop coefficient (Kc) through the season",
        "kc_nota": "How much water the crop uses compared with a reference grass.",
        "balance_titulo": "Monthly water balance (mm)",
        "balance_nota": "What the crop needs, what the rain covers and what irrigation adds.",
        "serie_etc": "1. Crop water use",
        "serie_lluvia": "2. Useful rain",
        "serie_riego": "3. Irrigation",
        "horas_titulo": "Hours of drip irrigation per day (monthly average)",
        "serie_horas": "Hours per day",
        "programa_intro": "Month-by-month schedule for the options in the sidebar.",
        "col_mes": "Month",
        "columnas": {
            "etc_mm": "Crop water use (mm)",
            "lluvia_mm": "Rain (mm)",
            "lluvia_efectiva_mm": "Useful rain (mm)",
            "neta_mm": "Net irrigation (mm)",
            "bruta_mm": "Gross irrigation (mm)",
            "volumen_m3_ha": "Volume (m³/ha)",
            "bruta_mm_dia": "Irrigation (mm/day)",
            "horas_dia": "Hours/day",
        },
        "descargar": "Download this schedule (CSV)",
        "archivo": "irrigation",
        "metodo": """
**1. Reference evapotranspiration (ET0).** How much water a well-watered reference grass
would lose with that day's sun, temperature, humidity and wind. I calculate it with the
FAO-56 Penman-Monteith equation; my values match the ones INIA publishes for the station
(correlation 0.998).

**2. Crop water use (ETc = Kc × ET0).** Each crop uses a different share of ET0, and that
share (Kc) changes as the canopy grows. Kc values come from FAO-56 Table 12. For this crop:
{fuente_kc}.

**3. Useful rain.** Not all rain reaches the roots. I use the USDA Soil Conservation Service
method, the same one in FAO's CROPWAT program.

**4. Irrigation.** Irrigation = (crop water use − useful rain) ÷ system efficiency.
1 mm over one hectare is 10 m³ of water.

**5. Hours per day.** The drip system applies emitters × flow ÷ area per plant
(here {intensidad} mm/h). Dividing the daily need by that rate gives the hours.

**Keep in mind:** the calculation is monthly and does not carry soil water over from one
month to the next. Kc values and drip systems are typical values for central Chile, not
data from a specific farm. The climate model gives more ET0 than the station, mainly
because the station records very little wind.

**Data:** INIA agrometeorological network (eight stations: Rayentué, Liceo Juan Buchanan,
El Tambo and Peor es Nada in O'Higgins; San Jorge Los Niches, San Clemente, Santa Amada and
Miraflores in Maule) and Open-Meteo. Full details and code on [GitHub]({url}).
""",
        "pie": "Weather data: Red Agrometeorológica de INIA and Open-Meteo · Method: FAO-56",
        "cultivos": {
            "Cerezo": "Cherry", "Manzano": "Apple", "Nogal": "Walnut",
            "Arándano": "Blueberry", "Maíz": "Maize (grain)",
        },
        "fuentes_kc": {
            "Cerezo": "apples, cherries and pears with active ground cover and killing frost",
            "Manzano": "apples, cherries and pears with active ground cover and killing frost",
            "Nogal": "walnut orchard",
            "Arándano": "berries (bushes), because FAO-56 has no blueberry-specific values",
            "Maíz": "maize, field (grain)",
        },
        "meses": ["January", "February", "March", "April", "May", "June", "July",
                  "August", "September", "October", "November", "December"],
        "meses_cortos": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul",
                         "Aug", "Sep", "Oct", "Nov", "Dec"],
        "miles": ",",
        "decimal": ".",
    },
    "es": {
        "titulo_pagina": "Planificador de riego · Chile central",
        "titulo": "💧 Planificador de riego por goteo para la zona central de Chile",
        "intro": (
            "¿Cuánta agua necesita un huerto en la zona central de Chile y cuántas horas al día tiene "
            "que funcionar el goteo? Hice esta herramienta como ingeniera agrónoma para responder "
            "esas dos preguntas con el método FAO-56 y datos reales de estaciones meteorológicas "
            "de INIA. Elige la estación más cercana a tu campo, un cultivo y una temporada a la "
            "izquierda, o cambia el sistema de goteo para ver cómo cambia el programa de riego."
        ),
        "autora": "Por Ignacia Farias Farias · Ingeniera Agrónoma, Universidad Católica del Maule",
        "codigo": "Código en GitHub",
        "tu_campo": "🌱 Tu campo",
        "cultivo": "Cultivo",
        "datos_clima": "Datos de clima",
        "estacion": "Estación INIA",
        "estacion_ayuda": "Elige la estación más cercana a tu campo. Están ordenadas de norte a sur.",
        "fuente_inia": "Estación meteorológica (INIA, {estacion})",
        "fuente_modelo": f"Modelo climático (Open-Meteo, {PERIODO_MODELO})",
        "temporada": "Temporada (julio a junio)",
        "temporada_desde": "Temporada que empieza en julio de",
        "mover_fecha": "Mover fecha de brotación o siembra (días desde el {fecha})",
        "mover_fecha_ayuda": "Negativo = antes, positivo = después.",
        "sistema": "🚿 Sistema de goteo",
        "entre_hilera": "Distancia entre hileras (m)",
        "sobre_hilera": "Distancia sobre la hilera (m)",
        "emisores": "Goteros por planta",
        "caudal": "Caudal del gotero (L/h)",
        "eficiencia": "Eficiencia del sistema",
        "eficiencia_ayuda": "Parte del agua aplicada que llega a las raíces.",
        "sin_datos": "Todavía no hay datos de clima para la temporada {temporada}. "
                     "Elige otra temporada.",
        "subtitulo": "{cultivo}, temporada {temporada}",
        "fuente_corta_inia": "la estación INIA",
        "fuente_corta_modelo": "el modelo Open-Meteo",
        "resumen": (
            "Con el clima de {fuente}, este campo de {cultivo} necesitó cerca de "
            "**{volumen} m³ de agua de riego por hectárea** en la temporada. "
            "El mes de mayor demanda fue **{mes}**, cuando el goteo tuvo que funcionar "
            "cerca de **{horas} horas al día**."
        ),
        "m_etc": "Consumo del cultivo (ETc)",
        "m_etc_ayuda": "Agua que el cultivo transpira y evapora durante la temporada.",
        "m_lluvia": "Lluvia aprovechable",
        "m_lluvia_ayuda": "Lluvia efectiva (método USDA), solo en los meses con cultivo activo.",
        "m_riego": "Agua de riego",
        "m_riego_ayuda": "Riego bruto, considerando la eficiencia del sistema.",
        "m_horas": "Tiempo de riego en el peak",
        "m_horas_ayuda": "Este sistema de goteo aplica {intensidad} mm por hora.",
        "unidad_horas": "h/día",
        "tab_balance": "📊 Balance hídrico",
        "tab_programa": "🗓️ Programa mensual",
        "tab_metodo": "📖 Cómo funciona",
        "tab_diario": "💧 Calendario diario",
        "tab_semana": "🔮 Próximos 7 días",
        "semana_intro": (
            "Un plan para esta semana, para un campo como el tuyo cerca de la estación INIA {estacion}. "
            "Dile a la app cuándo regaste por última vez; desde ahí sigue el suelo con el clima de los "
            "días pasados y el pronóstico de 7 días, y te dice qué día regar."
        ),
        "ultimo_riego": "Último riego (ese día el suelo quedó lleno)",
        "sin_pronostico": "No se pudo cargar el pronóstico del tiempo en este momento. Intenta de nuevo en unos minutos.",
        "s_proximo": "Próximo riego",
        "s_hoy": "Hoy",
        "s_ninguno": "Esta semana no",
        "s_horas": "Tiempo de riego",
        "s_lluvia": "Lluvia pronosticada (7 días)",
        "s_et0": "ET0 de referencia (7 días)",
        "s_et0_ayuda": "ET0 del pronóstico corregida con la estación INIA (factor {factor} para este mes).",
        "s_grafico": "Agua disponible para la raíz (mm)",
        "s_grafico_nota": "Desde tu último riego hasta el final del pronóstico. Toca regar cuando la línea azul baja hasta la roja punteada.",
        "s_tabla": "Plan de la semana",
        "s_col": {"dia": "Día", "tmax": "T° máx (°C)", "lluvia": "Lluvia (mm)",
                  "prob": "Prob. lluvia (%)", "etc": "Consumo (mm)", "accion": "Qué hacer",
                  "horas": "Horas"},
        "accion_regar": "💧 Regar",
        "accion_esperar": "🌧️ Esperar la lluvia",
        "accion_nada": "—",
        "s_nota": (
            "Clima: pronóstico de Open-Meteo en la estación INIA {estacion}. La ET0 del modelo se multiplica "
            "por un factor mensual (estación / modelo) calculado con las temporadas que tienen datos de los dos. "
            "Si mañana es probable que llueva (60% o más), esa lluvia repone al menos la mitad del agua usada y "
            "el suelo aguanta un día más sin estrés, el riego se posterga para que el suelo guarde esa lluvia. Un riego largo se puede repartir en pulsos diarios "
            "hasta el siguiente. El pronóstico cambia: revísalo cada día."
        ),
        "dias_semana": ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"],
        "suelo_titulo": "🟫 Suelo",
        "suelo": "Tipo de suelo",
        "umbral": "Regar cuando se haya usado esta parte del agua fácilmente disponible",
        "umbral_ayuda": "Más bajo = riegos más frecuentes y más cortos. 1,0 = esperar hasta justo antes del estrés.",
        "diario_intro": (
            "Este calendario sigue el suelo día a día (FAO-56, capítulo 8). El suelo guarda el agua "
            "de las lluvias de invierno, el cultivo la va usando y el goteo la repone cuando llega "
            "al umbral que elegiste. Así se sabe **cuándo** regar, no solo cuánto."
        ),
        "d_riegos": "Riegos en la temporada",
        "d_primer": "Primer riego",
        "d_volumen": "Riego total",
        "d_volumen_ayuda": "Agua bruta con el balance diario del suelo. El método mensual da {mensual} m³/ha.",
        "d_intervalo": "Intervalo más corto",
        "d_dias": "días",
        "d_grafico": "Agua disponible para la raíz (mm)",
        "d_grafico_nota": "Cuando la línea azul baja hasta la línea roja punteada, toca regar.",
        "serie_agua": "Agua disponible",
        "serie_umbral": "Umbral de riego",
        "tt_fecha": "Fecha",
        "tt_serie": "Serie",
        "d_tabla": "Calendario de riegos",
        "d_col_fecha": "Fecha",
        "d_columnas": {
            "riego_neto_mm": "Neto (mm)",
            "riego_bruto_mm": "Bruto (mm)",
            "horas_riego": "Horas",
        },
        "d_nota": (
            "Supuestos: suelo según la Tabla 19 de FAO-56, raíces y fracción de agotamiento según la "
            "Tabla 22, y {fw:.0%} del suelo mojado por el goteo. El suelo parte a capacidad de campo el "
            "1 de julio. Los riegos largos se pueden dividir en pulsos diarios."
        ),
        "suelos": {
            "Arenoso": "Arenoso", "Arenoso franco": "Arenoso franco", "Franco arenoso": "Franco arenoso",
            "Franco": "Franco", "Franco limoso": "Franco limoso",
            "Franco arcillo limoso": "Franco arcillo limoso", "Arcilloso": "Arcilloso",
        },
        "kc_titulo": "Coeficiente de cultivo (Kc) durante la temporada",
        "kc_nota": "Cuánta agua usa el cultivo en comparación con un pasto de referencia.",
        "balance_titulo": "Balance hídrico mensual (mm)",
        "balance_nota": "Lo que necesita el cultivo, lo que cubre la lluvia y lo que aporta el riego.",
        "serie_etc": "1. Consumo del cultivo",
        "serie_lluvia": "2. Lluvia aprovechable",
        "serie_riego": "3. Riego",
        "horas_titulo": "Horas de riego por goteo al día (promedio mensual)",
        "serie_horas": "Horas al día",
        "programa_intro": "Programa mes a mes con las opciones de la barra lateral.",
        "col_mes": "Mes",
        "columnas": {
            "etc_mm": "Consumo del cultivo (mm)",
            "lluvia_mm": "Lluvia (mm)",
            "lluvia_efectiva_mm": "Lluvia aprovechable (mm)",
            "neta_mm": "Riego neto (mm)",
            "bruta_mm": "Riego bruto (mm)",
            "volumen_m3_ha": "Volumen (m³/ha)",
            "bruta_mm_dia": "Riego (mm/día)",
            "horas_dia": "Horas/día",
        },
        "descargar": "Descargar este programa (CSV)",
        "archivo": "riego",
        "metodo": """
**1. Evapotranspiración de referencia (ET0).** Cuánta agua perdería un pasto de referencia
bien regado con el sol, la temperatura, la humedad y el viento de cada día. La calculo con la
ecuación FAO-56 Penman-Monteith, y mis valores coinciden con los que INIA publica para la
estación (correlación 0,998).

**2. Consumo del cultivo (ETc = Kc × ET0).** Cada cultivo consume una proporción distinta de
la ET0, y esa proporción (Kc) cambia a medida que crece el follaje. Los Kc vienen de la Tabla 12
de FAO-56. Para este cultivo: {fuente_kc}.

**3. Lluvia aprovechable.** No toda la lluvia llega a las raíces. Uso el método del USDA
Soil Conservation Service, el mismo del programa CROPWAT de FAO.

**4. Riego.** Riego = (consumo del cultivo − lluvia aprovechable) ÷ eficiencia del sistema.
1 mm sobre una hectárea son 10 m³ de agua.

**5. Horas al día.** El goteo aplica goteros × caudal ÷ superficie por planta
(aquí {intensidad} mm/h). Al dividir la necesidad diaria por esa intensidad se obtienen las horas.

**A tener en cuenta:** el cálculo es mensual y no traspasa el agua del suelo de un mes a otro.
Los Kc y los sistemas de goteo son valores típicos de la zona central, no datos de un campo
específico. El modelo climático da más ET0 que la estación, principalmente porque la estación
registra muy poco viento.

**Datos:** Red Agrometeorológica de INIA (ocho estaciones: Rayentué, Liceo Juan Buchanan,
El Tambo y Peor es Nada en O'Higgins; San Jorge Los Niches, San Clemente, Santa Amada y
Miraflores en el Maule) y Open-Meteo.
Todos los detalles y el código en [GitHub]({url}).
""",
        "pie": "Datos de clima: Red Agrometeorológica de INIA y Open-Meteo · Método: FAO-56",
        "cultivos": {
            "Cerezo": "Cerezo", "Manzano": "Manzano", "Nogal": "Nogal",
            "Arándano": "Arándano", "Maíz": "Maíz (grano)",
        },
        "fuentes_kc": {
            "Cerezo": "manzano, cerezo y peral con cubierta vegetal y con heladas",
            "Manzano": "manzano, cerezo y peral con cubierta vegetal y con heladas",
            "Nogal": "huerto de nogal",
            "Arándano": "berries (arbustos), porque FAO-56 no tiene valores propios para arándano",
            "Maíz": "maíz para grano",
        },
        "meses": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                  "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "meses_cortos": ["ene", "feb", "mar", "abr", "may", "jun", "jul",
                         "ago", "sep", "oct", "nov", "dic"],
        "miles": ".",
        "decimal": ",",
    },
}


def numero(valor, decimales, t):
    """Formatea un número con los separadores del idioma (7,330.5 en inglés; 7.330,5 en español)."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", t["decimal"]).replace("§", t["miles"])


def mes_largo(fecha, t):
    return f"{t['meses'][fecha.month - 1]} {fecha.year}"


def mes_corto(fecha, t):
    return f"{t['meses_cortos'][fecha.month - 1]} {fecha.year}"


# ---------------------------------------------------------------
# Carga de datos (se guarda en caché para que la app sea rápida)
# ---------------------------------------------------------------
@st.cache_data
def cargar_tabla_estaciones():
    return cargar_estaciones()


@st.cache_data
def cargar_configuracion():
    cultivos = pd.read_csv("kc_cultivos.csv").set_index("cultivo", drop=False)
    sistemas = pd.read_csv("riego_goteo.csv").set_index("cultivo", drop=False)
    suelos = pd.read_csv("suelos_fao56.csv").set_index("suelo")
    raices = pd.read_csv("suelo_raiz.csv").set_index("cultivo")
    return cultivos, sistemas, suelos, raices


@st.cache_data
def cargar_clima_inia(id_estacion):
    """
    Calcula la ET0 FAO-56 directamente desde los CSV de INIA en datos_inia/
    (mismas funciones de la etapa 1b), así la app no depende de la carpeta resultados.
    """
    estacion = cargar_tabla_estaciones().loc[id_estacion]
    datos = calcular_et0(cargar_datos_inia(id_estacion), latitud=estacion["latitud"],
                         altitud_m=estacion["altitud_m"])
    return datos.rename(columns={"et0_calculada": "et0_mm"})[["et0_mm", "lluvia_mm"]]


@st.cache_data
def cargar_clima_historico():
    return pd.read_csv(ARCHIVO_HISTORICO, parse_dates=["fecha"]).set_index("fecha")


@st.cache_data(ttl=3 * 60 * 60, show_spinner=False)
def cargar_pronostico(latitud, longitud):
    """Clima de los últimos 30 días y pronóstico de 7 días (se actualiza cada 3 horas)."""
    return descargar_pronostico(latitud, longitud)


@st.cache_data(show_spinner=False, persist="disk")
def calcular_factores_et0(id_estacion):
    """
    Factor mensual ET0 estación INIA / modelo Open-Meteo. Para Los Niches usa la serie
    histórica guardada (etapa 4); para las otras estaciones descarga el modelo en sus
    coordenadas para el mismo período de los datos INIA.
    """
    clima_estacion = cargar_clima_inia(id_estacion)
    if id_estacion == ESTACION_PRINCIPAL and ARCHIVO_HISTORICO.exists():
        modelo = cargar_clima_historico()["et0_mm"]
    else:
        estacion = cargar_tabla_estaciones().loc[id_estacion]
        modelo = descargar_et0_modelo(
            estacion["latitud"], estacion["longitud"],
            clima_estacion.index.min().strftime("%Y-%m-%d"),
            clima_estacion.index.max().strftime("%Y-%m-%d"))
    return factores_correccion_et0(clima_estacion["et0_mm"], modelo)


def cargar_factores_et0(id_estacion):
    """Igual que calcular_factores_et0, pero sin conexión devuelve factor 1 (sin guardarlo)."""
    try:
        return calcular_factores_et0(id_estacion)
    except Exception:
        return pd.Series(dtype=float)


def datos_de_temporada(datos, anio):
    """Recorta los datos a una temporada de julio a junio."""
    return datos.loc[f"{anio}-07-01":f"{anio + 1}-06-30"]


# ---------------------------------------------------------------
# Idioma
# ---------------------------------------------------------------
idioma_link = st.query_params.get("lang", "en")
if idioma_link not in IDIOMAS:
    idioma_link = "en"

st.set_page_config(page_title=TEXTOS[idioma_link]["titulo_pagina"], page_icon="💧",
                   layout="wide")

with st.sidebar:
    idioma = st.radio(
        "Language / Idioma", list(IDIOMAS), index=list(IDIOMAS).index(idioma_link),
        format_func=lambda codigo: IDIOMAS[codigo], horizontal=True,
    )
st.query_params["lang"] = idioma     # el link de la página queda con el idioma elegido
t = TEXTOS[idioma]

cultivos, sistemas, suelos, raices = cargar_configuracion()

st.title(t["titulo"])
st.markdown(t["intro"])
st.caption(f"{t['autora']} · [{t['codigo']}]({URL_GITHUB})")

# --- Barra lateral: opciones del usuario ---
with st.sidebar:
    st.header(t["tu_campo"])
    estaciones = cargar_tabla_estaciones()
    id_estacion = st.selectbox(
        t["estacion"], list(estaciones.index),
        index=list(estaciones.index).index(ESTACION_PRINCIPAL),
        format_func=lambda e: (f"{estaciones.loc[e, 'nombre']} ({estaciones.loc[e, 'comuna']}, "
                               f"{estaciones.loc[e, 'region']})"),
        help=t["estacion_ayuda"],
    )
    estacion_sel = estaciones.loc[id_estacion]
    cultivo_es = st.selectbox(
        t["cultivo"], list(cultivos.index), format_func=lambda c: t["cultivos"].get(c, c)
    )

    fuentes = ["inia"]
    if ARCHIVO_HISTORICO.exists() and id_estacion == ESTACION_PRINCIPAL:
        fuentes.append("modelo")   # la serie histórica (etapa 4) es de Los Niches
    fuente = st.radio(t["datos_clima"], fuentes,
                      format_func=lambda f: (t["fuente_inia"].format(estacion=estacion_sel["nombre"])
                                             if f == "inia" else t["fuente_modelo"]))

    if fuente == "inia":
        temporadas = sorted(TEMPORADAS_INIA, reverse=True)
        anio = st.selectbox(t["temporada"], temporadas, format_func=nombre_temporada)
        clima = datos_de_temporada(cargar_clima_inia(id_estacion), anio)
    else:
        anio = st.slider(t["temporada_desde"], PRIMERA_TEMPORADA_HISTORICA,
                         ULTIMA_TEMPORADA_HISTORICA, TEMPORADA_PRINCIPAL)
        clima = datos_de_temporada(cargar_clima_historico(), anio)

    cultivo = cultivos.loc[cultivo_es].copy()
    fecha_base = pd.Timestamp(f"2001-{cultivo['inicio']}")
    desfase = st.slider(
        t["mover_fecha"].format(fecha=f"{fecha_base.day} {t['meses_cortos'][fecha_base.month - 1]}"),
        -30, 30, 0, help=t["mover_fecha_ayuda"],
    )
    inicio = fecha_base + pd.Timedelta(days=desfase)
    cultivo["inicio"] = inicio.strftime("%m-%d")

    st.header(t["sistema"])
    base = sistemas.loc[cultivo_es]
    sistema = {
        "cultivo": cultivo_es,
        "entre_hilera_m": st.number_input(t["entre_hilera"], 0.1, 15.0,
                                          float(base["entre_hilera_m"]), 0.05),
        "sobre_hilera_m": st.number_input(t["sobre_hilera"], 0.05, 15.0,
                                          float(base["sobre_hilera_m"]), 0.05),
        "emisores_por_unidad": st.number_input(t["emisores"], 1, 50,
                                               int(base["emisores_por_unidad"])),
        "caudal_emisor_lph": st.number_input(t["caudal"], 0.1, 20.0,
                                             float(base["caudal_emisor_lph"]), 0.1),
        "eficiencia": st.slider(t["eficiencia"], 0.60, 1.00,
                                float(base["eficiencia"]), 0.01,
                                help=t["eficiencia_ayuda"]),
    }

    st.header(t["suelo_titulo"])
    lista_suelos = list(suelos.index)
    suelo_nombre = st.selectbox(t["suelo"], lista_suelos,
                                index=lista_suelos.index(SUELO_POR_DEFECTO),
                                format_func=lambda x: t["suelos"].get(x, x))
    raiz = raices.loc[cultivo_es]
    umbral = st.slider(t["umbral"], 0.2, 1.0, float(raiz["umbral_raw"]), 0.1,
                       help=t["umbral_ayuda"])

# --- Cálculos (mismas funciones de las etapas 2 y 3) ---
if clima.empty:
    st.warning(t["sin_datos"].format(temporada=nombre_temporada(anio)))
    st.stop()

tabla = clima[["lluvia_mm"]].copy()
tabla[f"kc_{cultivo_es}"] = curva_kc(tabla.index, cultivo, anio)
tabla[f"etc_{cultivo_es}"] = tabla[f"kc_{cultivo_es}"] * clima["et0_mm"]
programa = programa_mensual(tabla, pd.Series(sistema))
intensidad = intensidad_aplicacion(sistema)

nombre_cultivo = t["cultivos"].get(cultivo_es, cultivo_es)
mes_pico = programa["bruta_mm"].idxmax()
volumen_total = programa["volumen_m3_ha"].sum()
horas_pico = programa.loc[mes_pico, "horas_dia"]
fuente_corta = t["fuente_corta_inia"] if fuente == "inia" else t["fuente_corta_modelo"]

# --- Resumen en palabras ---
st.subheader(t["subtitulo"].format(cultivo=nombre_cultivo, temporada=nombre_temporada(anio)))
st.markdown(t["resumen"].format(
    fuente=fuente_corta,
    cultivo=nombre_cultivo.lower(),
    volumen=numero(volumen_total, 0, t),
    mes=mes_largo(mes_pico, t),
    horas=numero(horas_pico, 1, t),
))

c1, c2, c3, c4 = st.columns(4)
with c1.container(border=True):
    st.metric(t["m_etc"], f"{numero(programa['etc_mm'].sum(), 0, t)} mm", help=t["m_etc_ayuda"])
with c2.container(border=True):
    st.metric(t["m_lluvia"], f"{numero(programa['lluvia_efectiva_mm'].sum(), 0, t)} mm",
              help=t["m_lluvia_ayuda"])
with c3.container(border=True):
    st.metric(t["m_riego"], f"{numero(volumen_total, 0, t)} m³/ha", help=t["m_riego_ayuda"])
with c4.container(border=True):
    st.metric(t["m_horas"], f"{numero(horas_pico, 1, t)} {t['unidad_horas']}",
              help=t["m_horas_ayuda"].format(intensidad=numero(intensidad, 2, t)))

def grafico_agua(agua, t):
    """Agua disponible y umbral de riego, sin zoom (en el celular el zoom se activa sin querer)."""
    largo = agua.rename_axis("fecha").reset_index().melt(
        "fecha", var_name="serie", value_name="mm")
    grafico = alt.Chart(largo).mark_line(strokeWidth=2.2).encode(
        # Una etiqueta por día en el plan semanal; en la temporada, una por semana
        x=alt.X("fecha:T", title=None, axis=alt.Axis(
            format="%d-%m", labelAngle=-90, tickCount="day" if len(agua) <= 45 else "week")),
        y=alt.Y("mm:Q", title="mm", scale=alt.Scale(zero=True)),
        color=alt.Color("serie:N", title=None,
                        scale=alt.Scale(domain=list(agua.columns), range=["#2E6FB7", "#C0392B"]),
                        legend=alt.Legend(orient="bottom", symbolStrokeWidth=3)),
        # Agua disponible: línea continua; umbral: línea punteada
        strokeDash=alt.StrokeDash("serie:N", legend=None,
                                  scale=alt.Scale(domain=list(agua.columns), range=[[1, 0], [6, 4]])),
        tooltip=[alt.Tooltip("fecha:T", title=t["tt_fecha"], format="%d-%m-%Y"),
                 alt.Tooltip("serie:N", title=t["tt_serie"]),
                 alt.Tooltip("mm:Q", title="mm", format=".1f")],
    )
    st.altair_chart(grafico, width="stretch")


# --- Pestañas ---
tab_balance, tab_diario, tab_semana, tab_programa, tab_metodo = st.tabs(
    [t["tab_balance"], t["tab_diario"], t["tab_semana"], t["tab_programa"], t["tab_metodo"]]
)

with tab_balance:
    st.markdown(f"**{t['kc_titulo']}**")
    st.caption(t["kc_nota"])
    # Fechas en formato numérico (año-mes) para que no salgan los meses en inglés
    kc_datos = tabla[f"kc_{cultivo_es}"].rename("Kc").rename_axis("fecha").reset_index()
    st.altair_chart(
        alt.Chart(kc_datos).mark_line(color=VERDE).encode(
            x=alt.X("fecha:T", title=None, axis=alt.Axis(format="%Y-%m", labelAngle=-90)),
            y=alt.Y("Kc:Q"),
        ),
        width="stretch",
    )

    st.markdown(f"**{t['balance_titulo']}**")
    st.caption(t["balance_nota"])
    balance = programa[["etc_mm", "lluvia_efectiva_mm", "bruta_mm"]].rename(columns={
        "etc_mm": t["serie_etc"],
        "lluvia_efectiva_mm": t["serie_lluvia"],
        "bruta_mm": t["serie_riego"],
    })
    balance.index = balance.index.strftime("%Y-%m")   # este formato mantiene el orden
    st.bar_chart(balance, stack=False, color=[VERDE, CELESTE, NARANJO])

    st.markdown(f"**{t['horas_titulo']}**")
    horas = programa["horas_dia"].copy()
    horas.index = horas.index.strftime("%Y-%m")
    st.bar_chart(horas.rename(t["serie_horas"]), color=NARANJO)

with tab_diario:
    st.markdown(t["diario_intro"])
    suelo = suelos.loc[suelo_nombre]
    taw = agua_total_disponible(suelo["theta_cc"], suelo["theta_pmp"],
                                raiz["zr_m"], raiz["fraccion_mojada"])
    entrada = pd.DataFrame({
        "et0_mm": clima["et0_mm"],
        "lluvia_mm": clima["lluvia_mm"],
        "kc": tabla[f"kc_{cultivo_es}"],
        "etc_mm": tabla[f"etc_{cultivo_es}"],
    })
    sim = simular_temporada(entrada, taw, raiz["p"], umbral, sistema["eficiencia"], intensidad)
    res = resumen_simulacion(sim)

    d1, d2, d3, d4 = st.columns(4)
    with d1.container(border=True):
        st.metric(t["d_riegos"], res["riegos"])
    with d2.container(border=True):
        primer = res["primer_riego"]
        st.metric(t["d_primer"],
                  f"{primer.day} {t['meses_cortos'][primer.month - 1]}" if res["riegos"] else "—")
    with d3.container(border=True):
        st.metric(t["d_volumen"], f"{numero(res['volumen_m3_ha'], 0, t)} m³/ha",
                  help=t["d_volumen_ayuda"].format(mensual=numero(volumen_total, 0, t)))
    with d4.container(border=True):
        intervalo = res["dias_entre_riegos_min"]
        st.metric(t["d_intervalo"], f"{intervalo} {t['d_dias']}" if intervalo else "—")

    st.markdown(f"**{t['d_grafico']}**")
    st.caption(t["d_grafico_nota"])
    agua = pd.DataFrame({
        t["serie_agua"]: (sim["taw_mm"] - sim["agotamiento_mm"]).round(1),
        t["serie_umbral"]: (sim["taw_mm"] - umbral * sim["raw_mm"]).round(1),
    })
    agua = agua[sim["activo"]]
    grafico_agua(agua, t)

    st.markdown(f"**{t['d_tabla']}**")
    calendario = sim[sim["riego_neto_mm"] > 0][list(t["d_columnas"])].rename(
        columns=t["d_columnas"]).round(1)
    calendario.index = [f"{f.day} {t['meses_cortos'][f.month - 1]} {f.year}"
                        for f in calendario.index]
    calendario.index.name = t["d_col_fecha"]
    st.dataframe(calendario, width="stretch", height=300)
    st.caption(t["d_nota"].format(fw=raiz["fraccion_mojada"]))

def mostrar_semana():
    """Pestaña con el plan de riego de los próximos 7 días (etapa 7)."""
    st.markdown(t["semana_intro"].format(estacion=estacion_sel["nombre"]))
    hoy = pd.Timestamp.now(tz="America/Santiago").normalize().tz_localize(None)
    ultimo = st.date_input(t["ultimo_riego"], value=(hoy - pd.Timedelta(days=3)).date(),
                           min_value=(hoy - pd.Timedelta(days=30)).date(),
                           max_value=hoy.date(), format="DD/MM/YYYY")
    try:
        pronostico = cargar_pronostico(estacion_sel["latitud"], estacion_sel["longitud"])
    except Exception:
        st.warning(t["sin_pronostico"])
        return

    factores = cargar_factores_et0(id_estacion)
    clima_semana = corregir_et0(pronostico, factores)
    kc = curva_kc(clima_semana.index, cultivo, temporada_de(hoy))
    suelo = suelos.loc[suelo_nombre]
    taw = agua_total_disponible(suelo["theta_cc"], suelo["theta_pmp"],
                                raiz["zr_m"], raiz["fraccion_mojada"])
    plan = plan_semanal(clima_semana, kc, hoy, pd.Timestamp(ultimo), taw, raiz["p"], umbral,
                        sistema["eficiencia"], intensidad)
    semana = plan[plan["pronostico"]]

    def dia_corto(fecha):
        return f"{t['dias_semana'][fecha.day_of_week]} {fecha.day} {t['meses_cortos'][fecha.month - 1]}"

    siguiente = proximo_riego(plan)
    s1, s2, s3, s4 = st.columns(4)
    with s1.container(border=True):
        if siguiente is None:
            st.metric(t["s_proximo"], t["s_ninguno"])
        else:
            st.metric(t["s_proximo"], t["s_hoy"] if siguiente[0] == hoy else dia_corto(siguiente[0]))
    with s2.container(border=True):
        horas = "—" if siguiente is None else f"{numero(siguiente[1], 1, t)} h"
        st.metric(t["s_horas"], horas)
    with s3.container(border=True):
        st.metric(t["s_lluvia"], f"{numero(semana['lluvia_mm'].sum(), 1, t)} mm")
    with s4.container(border=True):
        factor = factores.get(hoy.month, 1.0)
        st.metric(t["s_et0"], f"{numero(semana['et0_mm'].sum(), 1, t)} mm",
                  help=t["s_et0_ayuda"].format(factor=numero(factor, 2, t)))

    st.markdown(f"**{t['s_grafico']}**")
    st.caption(t["s_grafico_nota"])
    agua = plan[["agua_disponible_mm", "umbral_mm"]].rename(columns={
        "agua_disponible_mm": t["serie_agua"], "umbral_mm": t["serie_umbral"]})
    grafico_agua(agua, t)

    st.markdown(f"**{t['s_tabla']}**")
    col = t["s_col"]
    accion = [t["accion_regar"] if r > 0 else t["accion_esperar"] if e else t["accion_nada"]
              for r, e in zip(semana["riego_neto_mm"], semana["espera_lluvia"])]
    tabla_semana = pd.DataFrame({
        col["dia"]: [dia_corto(f) for f in semana.index],
        col["tmax"]: semana["tmax"].round(0),
        col["lluvia"]: semana["lluvia_mm"],
        col["prob"]: semana["prob_lluvia_pct"],
        col["etc"]: semana["etc_mm"].round(1),
        col["accion"]: accion,
        col["horas"]: [numero(h, 1, t) if h > 0 else "" for h in semana["horas_riego"]],
    })
    st.dataframe(tabla_semana, hide_index=True, width="stretch")
    st.caption(t["s_nota"].format(estacion=estacion_sel["nombre"]))


with tab_semana:
    mostrar_semana()

with tab_programa:
    st.markdown(t["programa_intro"])
    columnas = list(t["columnas"])
    tabla_mensual = programa[columnas].rename(columns=t["columnas"]).round(1)
    tabla_mensual.index = [mes_corto(f, t) for f in tabla_mensual.index]
    tabla_mensual.index.name = t["col_mes"]
    st.dataframe(tabla_mensual, width="stretch")
    st.download_button(
        t["descargar"],
        tabla_mensual.to_csv().encode("utf-8"),
        file_name=f"{t['archivo']}_{cultivo_es.lower()}_{nombre_temporada(anio)}.csv",
        mime="text/csv",
    )

with tab_metodo:
    st.markdown(t["metodo"].format(
        fuente_kc=t["fuentes_kc"].get(cultivo_es, cultivo["fuente_kc"]),
        intensidad=numero(intensidad, 2, t),
        url=URL_GITHUB,
    ))

st.divider()
st.caption(f"{t['pie']} · [github.com/Ifarf/riego-central-chile]({URL_GITHUB})")
