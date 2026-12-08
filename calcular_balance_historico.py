"""
Etapa 4: balance hídrico desde la temporada 1990-1991 hasta la más reciente, y la megasequía.

Pregunta: ¿cuánto cambiaron la lluvia, la ET0 y la necesidad de riego de los
cultivos desde que empezó la megasequía de Chile central (2010)?

Qué hace:
  1. Descarga de Open-Meteo la lluvia y la ET0 diarias de todas las temporadas
     (julio a junio) en las coordenadas de la estación INIA San Jorge Los Niches.
     El rango de temporadas se define en config.py.
     Los datos se guardan en datos_open_meteo/ para no descargarlos de nuevo.
  2. Para cada temporada calcula la lluvia total, la ET0 total y el riego bruto
     de los cinco cultivos, con los mismos métodos de las etapas 2 y 3
     (Kc de FAO-56, lluvia efectiva USDA, eficiencia del goteo).
  3. Compara el promedio de las temporadas antes de 2010 con el de la megasequía.

Nota: se usa la ET0 que entrega Open-Meteo, que en la etapa 1 coincidió con mi
cálculo FAO-56 (diferencia de 0,18 mm/día). En la etapa 1b vimos que el modelo da
más ET0 que la estación INIA, así que los valores absolutos de riego son altos;
lo importante aquí es la comparación entre periodos.

Ejecutar con:  python3 calcular_balance_historico.py
"""


import matplotlib.pyplot as plt
import pandas as pd
import requests

from calcular_riego import programa_mensual
from config import (ARCHIVO_HISTORICO, CARPETA_RESULTADOS, INICIO_MEGASEQUIA,
                    LATITUD_ESTACION, LONGITUD_ESTACION, PRIMERA_TEMPORADA_HISTORICA,
                    ULTIMA_TEMPORADA_HISTORICA, temporada_de)
from kc_fao56 import curva_kc

LATITUD = LATITUD_ESTACION
LONGITUD = LONGITUD_ESTACION
PRIMERA_TEMPORADA = PRIMERA_TEMPORADA_HISTORICA
ULTIMA_TEMPORADA = ULTIMA_TEMPORADA_HISTORICA

URL_API = "https://archive-api.open-meteo.com/v1/archive"
ARCHIVO_DATOS = ARCHIVO_HISTORICO
CARPETA_DATOS = ARCHIVO_DATOS.parent


def obtener_datos():
    """Descarga los datos diarios la primera vez; después los lee del archivo guardado."""
    if ARCHIVO_DATOS.exists():
        print(f"Leyendo datos guardados en {ARCHIVO_DATOS}")
        return pd.read_csv(ARCHIVO_DATOS, parse_dates=["fecha"]).set_index("fecha")

    n = ULTIMA_TEMPORADA - PRIMERA_TEMPORADA + 1
    print(f"Descargando {n} temporadas desde Open-Meteo (puede tardar unos segundos)...")
    parametros = {
        "latitude": LATITUD,
        "longitude": LONGITUD,
        "start_date": f"{PRIMERA_TEMPORADA}-07-01",
        "end_date": f"{ULTIMA_TEMPORADA + 1}-06-30",
        "daily": "precipitation_sum,et0_fao_evapotranspiration",
        "timezone": "America/Santiago",
    }
    respuesta = requests.get(URL_API, params=parametros, timeout=120)
    respuesta.raise_for_status()
    diario = pd.DataFrame(respuesta.json()["daily"])
    diario = diario.rename(columns={
        "time": "fecha",
        "precipitation_sum": "lluvia_mm",
        "et0_fao_evapotranspiration": "et0_mm",
    })
    diario["fecha"] = pd.to_datetime(diario["fecha"])
    diario = diario.set_index("fecha")

    CARPETA_DATOS.mkdir(exist_ok=True)
    diario.to_csv(ARCHIVO_DATOS, index_label="fecha")
    return diario


def riego_de_una_temporada(datos_temporada, anio, cultivos, sistemas):
    """Riego bruto (m3/ha) de cada cultivo en una temporada."""
    tabla = datos_temporada[["lluvia_mm"]].copy()
    for _, cultivo in cultivos.iterrows():
        nombre = cultivo["cultivo"]
        tabla[f"kc_{nombre}"] = curva_kc(tabla.index, cultivo, anio)
        tabla[f"etc_{nombre}"] = tabla[f"kc_{nombre}"] * datos_temporada["et0_mm"]

    resultado = {}
    for _, sistema in sistemas.iterrows():
        programa = programa_mensual(tabla, sistema)
        resultado[sistema["cultivo"]] = programa["volumen_m3_ha"].sum()
    return resultado


def calcular_temporadas(diario, cultivos, sistemas):
    """Una fila por temporada con lluvia, ET0 y riego bruto de cada cultivo."""
    diario = diario.copy()
    diario["temporada"] = [temporada_de(f) for f in diario.index]

    filas = []
    for anio in range(PRIMERA_TEMPORADA, ULTIMA_TEMPORADA + 1):
        datos = diario[diario["temporada"] == anio]
        fila = {
            "temporada": f"{anio}-{anio + 1}",
            "anio_inicio": anio,
            "periodo": "Megasequía" if anio >= INICIO_MEGASEQUIA else "Antes de 2010",
            "dias": len(datos),
            "lluvia_mm": datos["lluvia_mm"].sum(),
            "et0_mm": datos["et0_mm"].sum(),
        }
        riego = riego_de_una_temporada(datos, anio, cultivos, sistemas)
        for cultivo, volumen in riego.items():
            fila[f"riego_{cultivo}_m3_ha"] = volumen
        filas.append(fila)
    return pd.DataFrame(filas).set_index("temporada").round(0)


def comparar_periodos(temporadas):
    """Promedio de cada periodo y cambio porcentual durante la megasequía."""
    columnas = [c for c in temporadas.columns if c.endswith("_mm") or c.endswith("_m3_ha")]
    promedios = temporadas.groupby("periodo")[columnas].mean().T
    promedios = promedios[["Antes de 2010", "Megasequía"]]
    promedios["cambio_%"] = (
        (promedios["Megasequía"] - promedios["Antes de 2010"]) / promedios["Antes de 2010"] * 100
    )
    return promedios.round(1)


def graficar(temporadas, cultivos):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    etiquetas = temporadas.index
    posiciones = range(len(temporadas))
    colores = ["tab:blue" if p == "Antes de 2010" else "tab:orange"
               for p in temporadas["periodo"]]

    # Gráfico 1: lluvia por temporada, con el promedio de cada periodo
    fig, ax = plt.subplots(figsize=(12, 4.8))
    ax.bar(posiciones, temporadas["lluvia_mm"], color=colores)
    for periodo, color in [("Antes de 2010", "tab:blue"), ("Megasequía", "tab:orange")]:
        es_periodo = (temporadas["periodo"] == periodo).values
        indices = [i for i, si in zip(posiciones, es_periodo) if si]
        promedio = temporadas.loc[es_periodo, "lluvia_mm"].mean()
        ax.hlines(promedio, indices[0] - 0.4, indices[-1] + 0.4, colors=color,
                  linestyles="--", label=f"Promedio {periodo.lower()}: {promedio:.0f} mm")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(etiquetas, rotation=90, fontsize=8)
    ax.set_title("Lluvia por temporada (julio a junio) – Los Niches, Curicó")
    ax.set_ylabel("mm/temporada")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "historico_lluvia_temporadas.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: ET0 y lluvia por temporada
    fig, ax = plt.subplots(figsize=(12, 4.8))
    ax.plot(posiciones, temporadas["et0_mm"], marker="o", label="ET0")
    ax.plot(posiciones, temporadas["lluvia_mm"], marker="o", label="Lluvia")
    corte = list(temporadas["anio_inicio"]).index(INICIO_MEGASEQUIA)
    ax.axvspan(corte - 0.5, len(temporadas) - 0.5, color="tab:orange", alpha=0.1,
               label="Megasequía")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(etiquetas, rotation=90, fontsize=8)
    ax.set_title("ET0 y lluvia por temporada – Los Niches, Curicó (Open-Meteo)")
    ax.set_ylabel("mm/temporada")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "historico_et0_vs_lluvia.png", dpi=150)
    plt.close(fig)

    # Gráfico 3: riego bruto de cada cultivo por temporada
    fig, ax = plt.subplots(figsize=(12, 4.8))
    for nombre in cultivos["cultivo"]:
        ax.plot(posiciones, temporadas[f"riego_{nombre}_m3_ha"], marker="o",
                markersize=3, label=nombre)
    ax.axvspan(corte - 0.5, len(temporadas) - 0.5, color="tab:orange", alpha=0.1)
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(etiquetas, rotation=90, fontsize=8)
    ax.set_title("Riego bruto por goteo de cada temporada (zona sombreada: megasequía)")
    ax.set_ylabel("m³/ha")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "historico_riego_cultivos.png", dpi=150)
    plt.close(fig)


def main():
    cultivos = pd.read_csv("kc_cultivos.csv")
    sistemas = pd.read_csv("riego_goteo.csv")
    diario = obtener_datos()

    temporadas = calcular_temporadas(diario, cultivos, sistemas)
    comparacion = comparar_periodos(temporadas)

    print("\nPromedio por periodo y cambio durante la megasequía:\n")
    print(comparacion.to_string())

    mas_seca = temporadas["lluvia_mm"].idxmin()
    mas_lluviosa = temporadas["lluvia_mm"].idxmax()
    print(f"\nTemporada más seca:     {mas_seca} ({temporadas.loc[mas_seca, 'lluvia_mm']:.0f} mm)")
    print(f"Temporada más lluviosa: {mas_lluviosa} ({temporadas.loc[mas_lluviosa, 'lluvia_mm']:.0f} mm)")

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    temporadas.to_csv(CARPETA_RESULTADOS / "historico_temporadas.csv")
    comparacion.to_csv(CARPETA_RESULTADOS / "historico_comparacion_periodos.csv")
    graficar(temporadas, cultivos)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
