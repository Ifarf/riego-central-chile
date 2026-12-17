"""
Etapa 1b: ET0 con datos de una estación real de la Red Agrometeorológica INIA.

Estación: San Jorge Los Niches, Curicó (INIA)
  Latitud -35.0917, longitud -71.1206, altitud 310 m
  Viento medido a 2 m (ficha de la estación, Dirección Meteorológica de Chile)

Qué hace:
  1. Lee todos los CSV descargados desde agrometeorologia.cl que están en datos_inia/
     (clima, lluvia y ET0 de INIA) y los une en una sola tabla diaria.
  2. Calcula la ET0 diaria con FAO-56 Penman-Monteith (archivo et0_fao56.py).
  3. Compara mi cálculo con la ET0 que publica INIA para la misma estación.
  4. Resume cada temporada: ET0, lluvia y viento promedio.
  5. Si existe resultados/et0_diaria.csv (etapa 1, Open-Meteo), compara la estación
     con el modelo.
  6. Guarda una tabla CSV y gráficos en la carpeta "resultados".

Fuente de los datos: Red Agrometeorológica de INIA (agrometeorologia.cl),
en colaboración con las instituciones que mantienen convenio con INIA.

Ejecutar con:  python3 calcular_et0_inia.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from config import (ALTITUD_ESTACION_M, CARPETA_DATOS_INIA, CARPETA_RESULTADOS,
                    ESTACION, ESTACION_PRINCIPAL, LATITUD_ESTACION, TEMPORADAS_INIA,
                    nombre_temporada, temporada_de)
from et0_fao56 import et0_penman_monteith

ARCHIVO_OPEN_METEO = CARPETA_RESULTADOS / "et0_diaria.csv"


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


def leer_todos(prefijo, nombres_columnas):
    """Lee y une todos los archivos de datos_inia/ que empiezan con el prefijo dado."""
    archivos = sorted(CARPETA_DATOS_INIA.glob(f"{prefijo}*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No hay archivos {prefijo}*.csv en {CARPETA_DATOS_INIA}/")
    partes = []
    for archivo in archivos:
        tabla = leer_csv_inia(archivo)
        tabla.columns = nombres_columnas
        partes.append(tabla)
    unida = pd.concat(partes).sort_index()
    return unida[~unida.index.duplicated(keep="last")]   # por si dos archivos se traslapan


def cargar_datos(estacion=ESTACION_PRINCIPAL):
    """
    Une clima, lluvia y ET0 de INIA de una estación en una sola tabla diaria.
    `estacion` es el id de estaciones.csv (por ejemplo "los_niches"); los archivos
    se llaman inia_clima_<id>_..., inia_lluvia_<id>_... e inia_et0_<id>_...
    """
    clima = leer_todos(f"inia_clima_{estacion}_",
                       ["tmin", "tmax", "hr_min", "hr_max", "rs", "viento_kmh"])
    lluvia = leer_todos(f"inia_lluvia_{estacion}_", ["lluvia_mm"])
    et0_inia = leer_todos(f"inia_et0_{estacion}_", ["et0_inia"])

    diario = clima.join(lluvia).join(et0_inia)
    diario["viento_2m"] = diario["viento_kmh"] / 3.6   # km/h a m/s

    # Solo las temporadas definidas en config.py
    diario["temporada"] = [temporada_de(f) for f in diario.index]
    return diario[diario["temporada"].isin(TEMPORADAS_INIA)]


def calcular_et0(diario, latitud=LATITUD_ESTACION, altitud_m=ALTITUD_ESTACION_M):
    """
    Aplica FAO-56 a cada día. El viento ya está medido a 2 m (altura estándar de
    las estaciones INIA). Por defecto usa la latitud y altitud de Los Niches.
    """
    valores = []
    for fecha, fila in diario.iterrows():
        et0 = et0_penman_monteith(
            tmax=fila["tmax"],
            tmin=fila["tmin"],
            hr_max=fila["hr_max"],
            hr_min=fila["hr_min"],
            viento_2m=fila["viento_2m"],
            rs=fila["rs"],
            latitud=latitud,
            altitud_m=altitud_m,
            dia_del_anio=fecha.day_of_year,
        )
        valores.append(round(et0, 2))
    diario["et0_calculada"] = valores
    return diario


def resumen_por_temporada(diario):
    """ET0, lluvia, viento y comparación con INIA para cada temporada."""
    filas = []
    for anio, datos in diario.groupby("temporada"):
        comun = datos.dropna(subset=["et0_inia"])
        dif = comun["et0_calculada"] - comun["et0_inia"]
        filas.append({
            "temporada": nombre_temporada(anio),
            "dias": len(datos),
            "et0_calculada_mm": round(datos["et0_calculada"].sum()),
            "lluvia_mm": round(datos["lluvia_mm"].sum()),
            "viento_medio_m_s": round(datos["viento_2m"].mean(), 2),
            "dias_con_et0_inia": len(comun),
            "correlacion_con_inia": round(comun["et0_calculada"].corr(comun["et0_inia"]), 3),
            "error_abs_medio_mm_dia": round(dif.abs().mean(), 2),
        })
    return pd.DataFrame(filas).set_index("temporada")


def comparar_con_inia(diario):
    """Diferencias entre mi ET0 y la de INIA, en todos los días que ambas existen."""
    comun = diario.dropna(subset=["et0_inia"])
    dif = comun["et0_calculada"] - comun["et0_inia"]
    print(f"\nComparación con la ET0 publicada por INIA ({len(comun)} días con dato):")
    print(f"  Mi ET0 total:    {comun['et0_calculada'].sum():.0f} mm")
    print(f"  ET0 INIA total:  {comun['et0_inia'].sum():.0f} mm")
    print(f"  Diferencia promedio: {dif.mean():+.2f} mm/día "
          f"(error absoluto medio {dif.abs().mean():.2f} mm/día)")
    print(f"  Correlación: {comun['et0_calculada'].corr(comun['et0_inia']):.3f}")


def graficar(diario):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    periodo = f"julio {min(TEMPORADAS_INIA)} a junio {max(TEMPORADAS_INIA) + 1}"

    # Gráfico 1: mi ET0 vs ET0 de INIA, día a día
    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.plot(diario.index, diario["et0_calculada"], label="ET0 calculada (FAO-56)")
    ax.plot(diario.index, diario["et0_inia"], label="ET0 publicada por INIA", alpha=0.7)
    ax.set_title(f"ET0 diaria – {ESTACION}, {periodo}")
    ax.set_ylabel("mm/día")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_et0_calculada_vs_inia.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: dispersión, para ver si los puntos caen sobre la línea 1:1
    comun = diario.dropna(subset=["et0_inia"])
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    for anio, datos in comun.groupby("temporada"):
        ax.scatter(datos["et0_inia"], datos["et0_calculada"], s=8, alpha=0.6,
                   label=nombre_temporada(anio))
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
    fig, ax = plt.subplots(figsize=(13, 4.5))
    ax.bar([p - 0.2 for p in posiciones], mensual["et0_calculada"], width=0.4, label="ET0")
    ax.bar([p + 0.2 for p in posiciones], mensual["lluvia_mm"], width=0.4, label="Lluvia")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(mensual.index.strftime("%b %Y"), rotation=90, fontsize=8)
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
    comparacion["temporada"] = [nombre_temporada(temporada_de(f)) for f in comparacion.index]

    print("\nEstación INIA vs. Open-Meteo, por temporada (mm):")
    print(comparacion.groupby("temporada").sum().round(0).to_string())

    mensual = comparacion.drop(columns="temporada").resample("MS").sum()
    posiciones = range(len(mensual))
    fig, axes = plt.subplots(2, 1, figsize=(13, 7), sharex=True)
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
    axes[1].set_xticklabels(mensual.index.strftime("%b %Y"), rotation=90, fontsize=8)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "inia_vs_open_meteo_mensual.png", dpi=150)
    plt.close(fig)


def main():
    diario = calcular_et0(cargar_datos())

    print(f"Estación: {ESTACION}")
    print(f"Días analizados: {len(diario)} "
          f"({diario.index.min():%d-%m-%Y} a {diario.index.max():%d-%m-%Y})\n")
    resumen = resumen_por_temporada(diario)
    print("Resumen por temporada:")
    print(resumen.to_string())

    comparar_con_inia(diario)

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    diario.to_csv(CARPETA_RESULTADOS / "inia_et0_diaria.csv", index_label="fecha")
    resumen.to_csv(CARPETA_RESULTADOS / "inia_resumen_temporadas.csv")
    graficar(diario)
    comparar_con_open_meteo(diario)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
