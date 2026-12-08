"""
Etapa 1b: ET0 con datos de una estación real de la Red Agrometeorológica INIA.

Estación: San Jorge Los Niches, Curicó (INIA)
  Latitud -35.0917, longitud -71.1206, altitud 310 m
  Viento medido a 2 m (ficha de la estación, Dirección Meteorológica de Chile)

Qué hace:
  1. Lee los tres CSV descargados desde agrometeorologia.cl (clima, lluvia y ET0 de INIA).
  2. Calcula la ET0 diaria con FAO-56 Penman-Monteith (archivo et0_fao56.py).
  3. Compara mi cálculo con la ET0 que publica INIA para la misma estación.
  4. Si existe resultados/et0_diaria.csv (etapa 1, Open-Meteo), compara la lluvia
     y la ET0 de la estación con las del modelo.
  5. Guarda una tabla CSV y gráficos en la carpeta "resultados".

Fuente de los datos: Red Agrometeorológica de INIA (agrometeorologia.cl),
en colaboración con las instituciones que mantienen convenio con INIA.

Ejecutar con:  python3 calcular_et0_inia.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from et0_fao56 import et0_penman_monteith

# ---------------------------------------------------------------
# Datos de la estación
# ---------------------------------------------------------------
ESTACION = "San Jorge Los Niches (INIA)"
LATITUD = -35.0917
ALTITUD_M = 310

CARPETA_DATOS = Path("datos_inia")
ARCHIVO_CLIMA = CARPETA_DATOS / "inia_clima_los_niches_2023-2024.csv"
ARCHIVO_LLUVIA = CARPETA_DATOS / "inia_lluvia_los_niches_2023-2024.csv"
ARCHIVO_ET0_INIA = CARPETA_DATOS / "inia_et0_los_niches_2023-2024.csv"
ARCHIVO_OPEN_METEO = Path("resultados") / "et0_diaria.csv"
CARPETA_RESULTADOS = Path("resultados")


def leer_csv_inia(ruta):
    """
    Lee un CSV de agrometeorologia.cl.
    Las 5 primeras líneas son encabezado del portal y al final hay una nota
    de uso de datos, así que solo se conservan las filas que tienen fecha.
    """
    tabla = pd.read_csv(ruta, skiprows=5)
    tabla = tabla.rename(columns={"Tiempo UTC-4": "fecha"})
    tabla["fecha"] = pd.to_datetime(tabla["fecha"], format="%d-%m-%Y", errors="coerce")
    tabla = tabla.dropna(subset=["fecha"]).set_index("fecha")
    # Se eliminan las columnas de "% de datos" (completitud de cada variable)
    columnas_datos = [c for c in tabla.columns if "% de datos" not in c]
    return tabla[columnas_datos].astype(float)


def cargar_datos():
    """Une clima, lluvia y ET0 de INIA en una sola tabla diaria."""
    clima = leer_csv_inia(ARCHIVO_CLIMA)
    clima.columns = ["tmin", "tmax", "hr_min", "hr_max", "rs", "viento_kmh"]

    lluvia = leer_csv_inia(ARCHIVO_LLUVIA)
    lluvia.columns = ["lluvia_mm"]

    et0_inia = leer_csv_inia(ARCHIVO_ET0_INIA)
    et0_inia.columns = ["et0_inia"]

    diario = clima.join(lluvia).join(et0_inia)
    diario["viento_2m"] = diario["viento_kmh"] / 3.6   # km/h a m/s
    return diario


def calcular_et0(diario):
    """Aplica FAO-56 a cada día. El viento ya está medido a 2 m."""
    valores = []
    for fecha, fila in diario.iterrows():
        et0 = et0_penman_monteith(
            tmax=fila["tmax"],
            tmin=fila["tmin"],
            hr_max=fila["hr_max"],
            hr_min=fila["hr_min"],
            viento_2m=fila["viento_2m"],
            rs=fila["rs"],
            latitud=LATITUD,
            altitud_m=ALTITUD_M,
            dia_del_anio=fecha.day_of_year,
        )
        valores.append(round(et0, 2))
    diario["et0_calculada"] = valores
    return diario


def comparar_con_inia(diario):
    """Diferencias entre mi ET0 y la de INIA, en los días que ambas existen."""
    comun = diario.dropna(subset=["et0_inia"])
    dif = comun["et0_calculada"] - comun["et0_inia"]
    print(f"\nComparación con la ET0 publicada por INIA ({len(comun)} días con dato):")
    print(f"  Mi ET0 total:    {comun['et0_calculada'].sum():.0f} mm")
    print(f"  ET0 INIA total:  {comun['et0_inia'].sum():.0f} mm")
    print(f"  Diferencia promedio: {dif.mean():+.2f} mm/día "
          f"(error absoluto medio {dif.abs().mean():.2f} mm/día)")
    print(f"  Correlación: {comun['et0_calculada'].corr(comun['et0_inia']):.3f}")
    return comun


def graficar(diario):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)

    # Gráfico 1: mi ET0 vs ET0 de INIA, día a día
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(diario.index, diario["et0_calculada"], label="ET0 calculada (FAO-56)")
    ax.plot(diario.index, diario["et0_inia"], label="ET0 publicada por INIA", alpha=0.7)
    ax.set_title(f"ET0 diaria – {ESTACION}, temporada 2023-2024")
    ax.set_ylabel("mm/día")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_et0_calculada_vs_inia.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: dispersión, para ver si los puntos caen sobre la línea 1:1
    comun = diario.dropna(subset=["et0_inia"])
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    ax.scatter(comun["et0_inia"], comun["et0_calculada"], s=10, alpha=0.6)
    limite = max(comun["et0_inia"].max(), comun["et0_calculada"].max()) + 0.5
    ax.plot([0, limite], [0, limite], color="gray", linestyle="--", label="Línea 1:1")
    ax.set_xlabel("ET0 INIA (mm/día)")
    ax.set_ylabel("ET0 calculada FAO-56 (mm/día)")
    ax.set_title("Mi cálculo vs. INIA")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_dispersion_et0.png", dpi=150)
    plt.close(fig)

    # Gráfico 3: balance mensual ET0 vs lluvia en la estación
    mensual = diario[["et0_calculada", "lluvia_mm"]].resample("MS").sum()
    posiciones = range(len(mensual))
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar([p - 0.2 for p in posiciones], mensual["et0_calculada"], width=0.4, label="ET0")
    ax.bar([p + 0.2 for p in posiciones], mensual["lluvia_mm"], width=0.4, label="Lluvia")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(mensual.index.strftime("%b %Y"), rotation=45, ha="right")
    ax.set_title(f"ET0 y lluvia mensual – {ESTACION}")
    ax.set_ylabel("mm/mes")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_et0_vs_lluvia_mensual.png", dpi=150)
    plt.close(fig)


def comparar_con_open_meteo(diario):
    """Compara la estación con el modelo de la etapa 1, si ese resultado existe."""
    if not ARCHIVO_OPEN_METEO.exists():
        print("\n(No se encontró resultados/et0_diaria.csv: corre primero calcular_et0.py "
              "si quieres comparar con Open-Meteo)")
        return

    modelo = pd.read_csv(ARCHIVO_OPEN_METEO, parse_dates=["fecha"]).set_index("fecha")
    comparacion = pd.DataFrame({
        "lluvia_estacion": diario["lluvia_mm"],
        "lluvia_open_meteo": modelo["lluvia_mm"],
        "et0_estacion": diario["et0_calculada"],
        "et0_open_meteo": modelo["et0_calculada"],
    }).dropna()

    print(f"\nEstación INIA vs. Open-Meteo ({len(comparacion)} días):")
    print(f"  Lluvia total: estación {comparacion['lluvia_estacion'].sum():.0f} mm, "
          f"Open-Meteo {comparacion['lluvia_open_meteo'].sum():.0f} mm")
    print(f"  ET0 total:    estación {comparacion['et0_estacion'].sum():.0f} mm, "
          f"Open-Meteo {comparacion['et0_open_meteo'].sum():.0f} mm")

    mensual = comparacion.resample("MS").sum()
    posiciones = range(len(mensual))
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    for ax, variable, titulo in [
        (axes[0], "lluvia", "Lluvia mensual"),
        (axes[1], "et0", "ET0 mensual"),
    ]:
        ax.bar([p - 0.2 for p in posiciones], mensual[f"{variable}_estacion"],
               width=0.4, label="Estación INIA")
        ax.bar([p + 0.2 for p in posiciones], mensual[f"{variable}_open_meteo"],
               width=0.4, label="Open-Meteo (modelo)")
        ax.set_title(titulo)
        ax.set_ylabel("mm/mes")
        ax.legend()
        ax.grid(axis="y", alpha=0.3)
    axes[1].set_xticks(list(posiciones))
    axes[1].set_xticklabels(mensual.index.strftime("%b %Y"), rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_vs_open_meteo_mensual.png", dpi=150)
    plt.close(fig)


def main():
    diario = cargar_datos()
    diario = calcular_et0(diario)

    print(f"Estación: {ESTACION}")
    print(f"Días analizados: {len(diario)} "
          f"({diario.index.min():%d-%m-%Y} a {diario.index.max():%d-%m-%Y})")
    print(f"ET0 total de la temporada: {diario['et0_calculada'].sum():.0f} mm")
    print(f"Lluvia total de la temporada: {diario['lluvia_mm'].sum():.0f} mm")

    comparar_con_inia(diario)

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    diario.to_csv(CARPETA_RESULTADOS / "inia_et0_diaria.csv", index_label="fecha")
    graficar(diario)
    comparar_con_open_meteo(diario)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
