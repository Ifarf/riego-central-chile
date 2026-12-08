"""
Etapa 2: evapotranspiración de cultivo (ETc) para cinco cultivos de la zona central.

ETc = Kc x ET0   (FAO-56, ecuación 56)

Cultivos: cerezo, manzano, nogal, arándano y maíz.
Los Kc y las fechas de cada etapa están en kc_cultivos.csv, con su fuente.
Puedes editar ese archivo para probar otras fechas o valores.

Usa la ET0 calculada en la etapa 1b (estación INIA San Jorge Los Niches).
Si también existe la ET0 de Open-Meteo (etapa 1), calcula la ETc con ambas
para mostrar cuánto cambia el resultado según la fuente del clima.

Ejecutar con:  python3 calcular_etc.py
(antes hay que correr calcular_et0_inia.py, y opcionalmente calcular_et0.py)
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from kc_fao56 import curva_kc

ARCHIVO_KC = Path("kc_cultivos.csv")
ARCHIVO_ET0_INIA = Path("resultados") / "inia_et0_diaria.csv"
ARCHIVO_ET0_OPEN_METEO = Path("resultados") / "et0_diaria.csv"
CARPETA_RESULTADOS = Path("resultados")
ANIO_INICIO_TEMPORADA = 2023   # temporada julio 2023 - junio 2024


def cargar_et0():
    """Lee la ET0 diaria de la estación y, si existe, la de Open-Meteo."""
    estacion = pd.read_csv(ARCHIVO_ET0_INIA, parse_dates=["fecha"]).set_index("fecha")
    et0 = pd.DataFrame({
        "et0_estacion": estacion["et0_calculada"],
        "lluvia_mm": estacion["lluvia_mm"],
    })
    if ARCHIVO_ET0_OPEN_METEO.exists():
        modelo = pd.read_csv(ARCHIVO_ET0_OPEN_METEO, parse_dates=["fecha"]).set_index("fecha")
        et0["et0_open_meteo"] = modelo["et0_calculada"]
    return et0


def calcular_kc_y_etc(et0, cultivos):
    """Agrega a la tabla el Kc diario y la ETc de cada cultivo."""
    tabla = et0.copy()
    for _, cultivo in cultivos.iterrows():
        nombre = cultivo["cultivo"]
        tabla[f"kc_{nombre}"] = curva_kc(tabla.index, cultivo, ANIO_INICIO_TEMPORADA)
        tabla[f"etc_{nombre}"] = (tabla[f"kc_{nombre}"] * tabla["et0_estacion"]).round(2)
        if "et0_open_meteo" in tabla:
            tabla[f"etc_om_{nombre}"] = (tabla[f"kc_{nombre}"] * tabla["et0_open_meteo"]).round(2)
    return tabla


def resumen_temporada(tabla, cultivos):
    """Tabla con la ETc total de cada cultivo y la lluvia caída durante su temporada."""
    filas = []
    for _, cultivo in cultivos.iterrows():
        nombre = cultivo["cultivo"]
        activo = tabla[f"kc_{nombre}"] > 0
        fila = {
            "cultivo": nombre,
            "desde": tabla.index[activo].min().strftime("%d-%m-%Y"),
            "hasta": tabla.index[activo].max().strftime("%d-%m-%Y"),
            "dias": int(activo.sum()),
            "etc_estacion_mm": round(tabla.loc[activo, f"etc_{nombre}"].sum()),
            "lluvia_en_temporada_mm": round(tabla.loc[activo, "lluvia_mm"].sum()),
        }
        if f"etc_om_{nombre}" in tabla:
            fila["etc_open_meteo_mm"] = round(tabla.loc[activo, f"etc_om_{nombre}"].sum())
        filas.append(fila)
    return pd.DataFrame(filas).set_index("cultivo")


def graficar(tabla, cultivos, resumen):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    nombres = list(cultivos["cultivo"])

    # Gráfico 1: curvas de Kc
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for nombre in nombres:
        ax.plot(tabla.index, tabla[f"kc_{nombre}"], label=nombre)
    ax.set_title("Curvas de Kc FAO-56 – temporada 2023-2024 (fechas de Curicó)")
    ax.set_ylabel("Kc")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_curvas_kc.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: ETc mensual por cultivo (con ET0 de la estación)
    columnas = [f"etc_{n}" for n in nombres]
    mensual = tabla[columnas].resample("MS").sum()
    mensual.columns = nombres
    mensual.index = mensual.index.strftime("%b %Y")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    mensual.plot(kind="bar", ax=ax, width=0.8)
    ax.set_title("ETc mensual por cultivo – estación INIA San Jorge Los Niches")
    ax.set_ylabel("mm/mes")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_mensual_por_cultivo.png", dpi=150)
    plt.close(fig)

    # Gráfico 3: ETc de la temporada por cultivo (estación vs Open-Meteo)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    posiciones = range(len(resumen))
    if "etc_open_meteo_mm" in resumen:
        ax.bar([p - 0.2 for p in posiciones], resumen["etc_estacion_mm"], width=0.4,
               label="ET0 estación INIA")
        ax.bar([p + 0.2 for p in posiciones], resumen["etc_open_meteo_mm"], width=0.4,
               label="ET0 Open-Meteo")
        ax.legend()
    else:
        ax.bar(posiciones, resumen["etc_estacion_mm"], width=0.6)
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(resumen.index)
    ax.set_title("ETc total de la temporada por cultivo")
    ax.set_ylabel("mm/temporada")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_temporada_por_cultivo.png", dpi=150)
    plt.close(fig)


def main():
    cultivos = pd.read_csv(ARCHIVO_KC)
    et0 = cargar_et0()
    tabla = calcular_kc_y_etc(et0, cultivos)
    resumen = resumen_temporada(tabla, cultivos)

    print("ETc de la temporada 2023-2024 por cultivo (mm):\n")
    print(resumen.to_string())

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    tabla.to_csv(CARPETA_RESULTADOS / "etc_diaria.csv", index_label="fecha")
    resumen.to_csv(CARPETA_RESULTADOS / "etc_resumen_temporada.csv")
    graficar(tabla, cultivos, resumen)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
