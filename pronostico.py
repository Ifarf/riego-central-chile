"""
Etapa 7: plan de riego para los próximos 7 días con el pronóstico del tiempo.

Idea: el agricultor sabe cuándo regó por última vez. Ese día el suelo quedó a
capacidad de campo. Desde ahí, el balance hídrico diario de la etapa 6 avanza con
el clima de los días pasados y después con el pronóstico de los próximos 7 días.
Así se sabe qué día de la semana toca regar y cuántas horas.

Datos: API de pronóstico de Open-Meteo (gratis, sin clave). Entrega la ET0 FAO-56
y la lluvia de los días pasados y de los próximos días.

Corrección de la ET0: en la etapa 1b vimos que el modelo de Open-Meteo da más ET0
que la estación INIA de Los Niches. Por eso la ET0 del pronóstico se multiplica por
un factor de cada mes: ET0 de la estación / ET0 del modelo, calculado con las
temporadas en que hay datos de los dos (mismas coordenadas de la estación).
La lluvia no se corrige, porque en la etapa 1b el modelo y la estación coincidieron.
"""

import pandas as pd
import requests

from balance_suelo import lluvia_efectiva_diaria, p_ajustado

URL_PRONOSTICO = "https://api.open-meteo.com/v1/forecast"
DIAS_PRONOSTICO = 7
DIAS_HISTORIA = 30      # hasta cuántos días atrás puede estar el último riego


def descargar_pronostico(latitud, longitud, dias_pasados=DIAS_HISTORIA,
                         dias_futuros=DIAS_PRONOSTICO):
    """Clima diario de los últimos días y de los próximos días (Open-Meteo)."""
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "daily": ("et0_fao_evapotranspiration,precipitation_sum,"
                  "precipitation_probability_max,temperature_2m_max,temperature_2m_min"),
        "timezone": "America/Santiago",
        "past_days": dias_pasados,
        "forecast_days": dias_futuros,
    }
    respuesta = requests.get(URL_PRONOSTICO, params=parametros, timeout=30)
    respuesta.raise_for_status()
    diario = pd.DataFrame(respuesta.json()["daily"]).rename(columns={
        "time": "fecha",
        "et0_fao_evapotranspiration": "et0_modelo_mm",
        "precipitation_sum": "lluvia_mm",
        "precipitation_probability_max": "prob_lluvia_pct",
        "temperature_2m_max": "tmax",
        "temperature_2m_min": "tmin",
    })
    diario["fecha"] = pd.to_datetime(diario["fecha"])
    diario = diario.set_index("fecha")
    diario["lluvia_mm"] = diario["lluvia_mm"].fillna(0.0)
    return diario


URL_ARCHIVO = "https://archive-api.open-meteo.com/v1/archive"


def descargar_et0_modelo(latitud, longitud, inicio, fin):
    """
    ET0 diaria del modelo de Open-Meteo (archivo histórico) en unas coordenadas,
    para calcular el factor de corrección de estaciones sin serie histórica guardada.
    """
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "start_date": inicio,
        "end_date": fin,
        "daily": "et0_fao_evapotranspiration",
        "timezone": "America/Santiago",
    }
    respuesta = requests.get(URL_ARCHIVO, params=parametros, timeout=60)
    respuesta.raise_for_status()
    diario = respuesta.json()["daily"]
    return pd.Series(diario["et0_fao_evapotranspiration"],
                     index=pd.to_datetime(diario["time"]), name="et0_mm")


def factores_correccion_et0(et0_estacion, et0_modelo):
    """
    Factor de cada mes (1 a 12) = suma de ET0 de la estación / suma de ET0 del modelo,
    usando solo los días en que hay datos de los dos.
    """
    juntos = pd.DataFrame({"estacion": et0_estacion, "modelo": et0_modelo}).dropna()
    por_mes = juntos.groupby(juntos.index.month).sum()
    return (por_mes["estacion"] / por_mes["modelo"]).round(3)


def corregir_et0(clima, factores):
    """Agrega la columna et0_mm: ET0 del modelo x factor del mes (1 si falta el mes)."""
    clima = clima.copy()
    factor = clima.index.month.map(lambda mes: factores.get(mes, 1.0))
    clima["factor_et0"] = factor.values
    clima["et0_mm"] = (clima["et0_modelo_mm"] * clima["factor_et0"]).round(2)
    return clima


PROB_LLUVIA_PARA_ESPERAR = 60   # % de probabilidad de lluvia para postergar un riego


def plan_semanal(clima, kc, hoy, ultimo_riego, taw, p_tabla, umbral_raw,
                 eficiencia, intensidad_mm_h, prob_minima=PROB_LLUVIA_PARA_ESPERAR):
    """
    Balance del suelo desde el último riego hasta el final del pronóstico.

    - El día del último riego el suelo queda a capacidad de campo (Dr = 0).
    - Entre ese día y ayer no se riega: el agotamiento crece con la ETc y baja con la lluvia.
    - Desde hoy se aplica la regla de la etapa 6: regar cuando el agotamiento llega a
      `umbral_raw` x RAW y reponer hasta capacidad de campo.
    - Si mañana viene lluvia (probabilidad >= `prob_minima`) que alcanza a reponer al
      menos la mitad del agua que falta, y el suelo aguanta un día más sin pasar el RAW,
      el riego se posterga: así el suelo tiene espacio para guardar esa lluvia en vez de
      perderla bajo las raíces. Una lluvia chica no justifica esperar.

    `clima` necesita las columnas et0_mm y lluvia_mm; `kc` es una serie con el Kc diario.
    """
    dias = clima.loc[ultimo_riego + pd.Timedelta(days=1):]
    filas = []
    dr = 0.0
    for i, (fecha, dia) in enumerate(dias.iterrows()):
        etc = kc.get(fecha, 0.0) * dia["et0_mm"]
        lluvia_ef = lluvia_efectiva_diaria(dia["lluvia_mm"], dia["et0_mm"])
        dr = min(max(dr - lluvia_ef + etc, 0.0), taw)
        raw = p_ajustado(p_tabla, etc) * taw
        pronostico = fecha >= hoy

        riego_neto = 0.0
        espera_lluvia = False
        if pronostico and kc.get(fecha, 0.0) > 0 and dr >= umbral_raw * raw:
            if i + 1 < len(dias) and llueve_manana(dias.iloc[i + 1], prob_minima, dr) \
                    and dr + etc <= raw:
                espera_lluvia = True     # el suelo aguanta hasta que llegue la lluvia
            else:
                riego_neto = dr
        agua_disponible = taw - dr
        if riego_neto:
            dr = 0.0

        riego_bruto = riego_neto / eficiencia
        filas.append({
            "fecha": fecha,
            "pronostico": pronostico,
            "et0_mm": round(dia["et0_mm"], 2),
            "lluvia_mm": round(dia["lluvia_mm"], 1),
            "prob_lluvia_pct": dia.get("prob_lluvia_pct"),
            "tmax": dia.get("tmax"),
            "etc_mm": round(etc, 2),
            "agua_disponible_mm": round(agua_disponible, 1),
            "umbral_mm": round(taw - umbral_raw * raw, 1),
            "riego_neto_mm": round(riego_neto, 1),
            "riego_bruto_mm": round(riego_bruto, 1),
            "horas_riego": round(riego_bruto / intensidad_mm_h, 1),
            "espera_lluvia": espera_lluvia,
        })
    return pd.DataFrame(filas).set_index("fecha")


def llueve_manana(dia, prob_minima, agotamiento_mm):
    """Lluvia probable que repone al menos la mitad del agua que falta en el suelo."""
    prob = dia.get("prob_lluvia_pct")
    prob = 100 if pd.isna(prob) else prob
    lluvia_ef = lluvia_efectiva_diaria(dia["lluvia_mm"], dia["et0_mm"])
    return prob >= prob_minima and lluvia_ef >= 0.5 * agotamiento_mm


def proximo_riego(plan):
    """Primer día del pronóstico con riego (fecha, horas) o None si no hay que regar."""
    riegos = plan[plan["pronostico"] & (plan["riego_neto_mm"] > 0)]
    if riegos.empty:
        return None
    fecha = riegos.index[0]
    return fecha, riegos.loc[fecha, "horas_riego"], riegos.loc[fecha, "riego_bruto_mm"]
