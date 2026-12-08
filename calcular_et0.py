"""
Etapa 1: ET0 diaria en la zona central de Chile con datos del modelo Open-Meteo.

Cubre las mismas temporadas que la estación INIA (config.py), para poder
comparar el modelo con la estación en la etapa 1b.

Qué hace:
  1. Descarga datos de clima horarios desde Open-Meteo (gratis, sin clave).
  2. Los resume a valores diarios (Tmax, Tmin, HR máx/mín, viento, radiación).
  3. Calcula la ET0 con FAO-56 Penman-Monteith (archivo et0_fao56.py).
  4. Compara el resultado con la ET0 que entrega Open-Meteo.
  5. Guarda una tabla CSV y dos gráficos en la carpeta "resultados".

Ejecutar con:  python calcular_et0.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import requests

from config import TEMPORADAS_INIA, nombre_temporada, temporada_de
from et0_fao56 import et0_penman_monteith, viento_a_2m

# ---------------------------------------------------------------
# Configuración: cambia estos valores para otra localidad
# (las temporadas se definen en config.py)
# ---------------------------------------------------------------
LUGAR = "Curicó"
LATITUD = -34.985      # negativa = hemisferio sur
LONGITUD = -71.239
FECHA_INICIO = f"{min(TEMPORADAS_INIA)}-07-01"   # temporadas agrícolas de julio a junio
FECHA_FIN = f"{max(TEMPORADAS_INIA) + 1}-06-30"

URL_API = "https://archive-api.open-meteo.com/v1/archive"
CARPETA_RESULTADOS = Path("resultados")


def descargar_datos():
    """Pide a Open-Meteo los datos horarios y diarios de la temporada."""
    parametros = {
        "latitude": LATITUD,
        "longitude": LONGITUD,
        "start_date": FECHA_INICIO,
        "end_date": FECHA_FIN,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation",
        "daily": "et0_fao_evapotranspiration,precipitation_sum",
        "wind_speed_unit": "ms",          # viento en m/s, como pide FAO-56
        "timezone": "America/Santiago",
    }
    respuesta = requests.get(URL_API, params=parametros, timeout=60)
    respuesta.raise_for_status()          # avisa si la descarga falló
    return respuesta.json()


def resumir_por_dia(datos):
    """Convierte los datos horarios en una tabla con una fila por día."""
    horario = pd.DataFrame(datos["hourly"])
    horario["time"] = pd.to_datetime(horario["time"])
    horario = horario.set_index("time")

    diario = pd.DataFrame({
        "tmax": horario["temperature_2m"].resample("D").max(),
        "tmin": horario["temperature_2m"].resample("D").min(),
        "hr_max": horario["relative_humidity_2m"].resample("D").max(),
        "hr_min": horario["relative_humidity_2m"].resample("D").min(),
        "viento_10m": horario["wind_speed_10m"].resample("D").mean(),
        # La radiación horaria viene en W/m2 (promedio de cada hora).
        # Suma de W/m2 x 3600 s = J/m2; dividido por 1 000 000 = MJ/m2/día.
        "rs": horario["shortwave_radiation"].resample("D").sum() * 3600 / 1_000_000,
    })

    # Datos que Open-Meteo ya entrega a paso diario
    extra = pd.DataFrame(datos["daily"])
    extra["time"] = pd.to_datetime(extra["time"])
    extra = extra.set_index("time")
    diario["lluvia_mm"] = extra["precipitation_sum"]
    diario["et0_openmeteo"] = extra["et0_fao_evapotranspiration"]
    return diario.dropna()


def calcular_et0(diario, altitud_m):
    """Aplica FAO-56 a cada día de la tabla."""
    valores = []
    for fecha, fila in diario.iterrows():
        et0 = et0_penman_monteith(
            tmax=fila["tmax"],
            tmin=fila["tmin"],
            hr_max=fila["hr_max"],
            hr_min=fila["hr_min"],
            viento_2m=viento_a_2m(fila["viento_10m"], 10),  # de 10 m a 2 m
            rs=fila["rs"],
            latitud=LATITUD,
            altitud_m=altitud_m,
            dia_del_anio=fecha.day_of_year,
        )
        valores.append(round(et0, 2))
    diario["et0_calculada"] = valores
    return diario


def graficar(diario):
    """Genera dos gráficos: ET0 diaria y balance mensual ET0 vs. lluvia."""
    CARPETA_RESULTADOS.mkdir(exist_ok=True)

    # Gráfico 1: ET0 diaria, cálculo propio vs. Open-Meteo
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(diario.index, diario["et0_calculada"], label="ET0 calculada (FAO-56)")
    ax.plot(diario.index, diario["et0_openmeteo"], label="ET0 Open-Meteo", alpha=0.6)
    ax.set_title(f"ET0 diaria – {LUGAR}, julio {FECHA_INICIO[:4]} a junio {FECHA_FIN[:4]}")
    ax.set_ylabel("mm/día")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "et0_diaria.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: totales mensuales de ET0 y lluvia (el déficit hídrico)
    mensual = diario[["et0_calculada", "lluvia_mm"]].resample("MS").sum()
    etiquetas = mensual.index.strftime("%b %Y")
    posiciones = range(len(mensual))
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar([p - 0.2 for p in posiciones], mensual["et0_calculada"], width=0.4, label="ET0")
    ax.bar([p + 0.2 for p in posiciones], mensual["lluvia_mm"], width=0.4, label="Lluvia")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(etiquetas, rotation=45, ha="right")
    ax.set_title(f"ET0 y lluvia mensual – {LUGAR}")
    ax.set_ylabel("mm/mes")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "et0_vs_lluvia_mensual.png", dpi=150)
    plt.close(fig)


def main():
    print(f"Descargando datos de {LUGAR} ({FECHA_INICIO} a {FECHA_FIN})...")
    datos = descargar_datos()
    altitud = datos["elevation"]   # Open-Meteo informa la altitud del punto
    print(f"Altitud del punto: {altitud} m")

    diario = resumir_por_dia(datos)
    diario = calcular_et0(diario, altitud)

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    diario.to_csv(CARPETA_RESULTADOS / "et0_diaria.csv", index_label="fecha")
    graficar(diario)

    diferencia = (diario["et0_calculada"] - diario["et0_openmeteo"]).abs().mean()
    print(f"\nDías analizados: {len(diario)}")
    print(f"Diferencia promedio con la ET0 de Open-Meteo: {diferencia:.2f} mm/día\n")

    # Totales por temporada (julio a junio)
    por_temporada = diario[["et0_calculada", "lluvia_mm"]].groupby(
        [nombre_temporada(temporada_de(f)) for f in diario.index]
    ).sum().round(0)
    por_temporada.columns = ["ET0 (mm)", "Lluvia (mm)"]
    print("Totales por temporada:")
    print(por_temporada.to_string())
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
