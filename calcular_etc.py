"""
Etapa 2: evapotranspiración de cultivo (ETc) para cinco cultivos de la zona central.

ETc = Kc x ET0   (FAO-56, ecuación 56)

Cultivos: cerezo, manzano, nogal, arándano y maíz.
Los Kc y las fechas de cada etapa están en kc_cultivos.csv, con su fuente.
Puedes editar ese archivo para probar otras fechas o valores.

Usa la ET0 calculada en la etapa 1b (estación INIA San Jorge Los Niches) y
calcula la ETc de cada temporada definida en config.py.

Ejecutar con:  python3 calcular_etc.py
(antes hay que correr calcular_et0_inia.py)
"""

import matplotlib.pyplot as plt
import pandas as pd

from config import (CARPETA_RESULTADOS, ESTACION, TEMPORADA_PRINCIPAL, TEMPORADAS_INIA,
                    nombre_temporada)
from kc_fao56 import curva_kc

ARCHIVO_KC = "kc_cultivos.csv"
ARCHIVO_ET0_INIA = CARPETA_RESULTADOS / "inia_et0_diaria.csv"


def cargar_et0():
    """ET0 diaria (mi cálculo FAO-56) y lluvia de la estación, con su temporada."""
    estacion = pd.read_csv(ARCHIVO_ET0_INIA, parse_dates=["fecha"]).set_index("fecha")
    return estacion[["et0_calculada", "lluvia_mm", "temporada"]].rename(
        columns={"et0_calculada": "et0_estacion"}
    )


def calcular_kc_y_etc(et0, cultivos):
    """Agrega a la tabla el Kc diario y la ETc de cada cultivo, temporada por temporada."""
    partes = []
    for anio, datos in et0.groupby("temporada"):
        tabla = datos.copy()
        for _, cultivo in cultivos.iterrows():
            nombre = cultivo["cultivo"]
            tabla[f"kc_{nombre}"] = curva_kc(tabla.index, cultivo, anio)
            tabla[f"etc_{nombre}"] = (tabla[f"kc_{nombre}"] * tabla["et0_estacion"]).round(2)
        partes.append(tabla)
    return pd.concat(partes).sort_index()


def resumen_temporadas(tabla, cultivos):
    """ETc total y lluvia durante la temporada activa de cada cultivo, por temporada."""
    filas = []
    for anio, datos in tabla.groupby("temporada"):
        for _, cultivo in cultivos.iterrows():
            nombre = cultivo["cultivo"]
            activo = datos[f"kc_{nombre}"] > 0
            filas.append({
                "temporada": nombre_temporada(anio),
                "cultivo": nombre,
                "desde": datos.index[activo].min().strftime("%d-%m-%Y"),
                "hasta": datos.index[activo].max().strftime("%d-%m-%Y"),
                "dias": int(activo.sum()),
                "etc_mm": round(datos.loc[activo, f"etc_{nombre}"].sum()),
                "lluvia_en_temporada_mm": round(datos.loc[activo, "lluvia_mm"].sum()),
            })
    return pd.DataFrame(filas)


def graficar(tabla, cultivos, resumen):
    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    nombres = list(cultivos["cultivo"])
    principal = tabla[tabla["temporada"] == TEMPORADA_PRINCIPAL]
    texto_principal = nombre_temporada(TEMPORADA_PRINCIPAL)

    # Gráfico 1: curvas de Kc (temporada más reciente)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for nombre in nombres:
        ax.plot(principal.index, principal[f"kc_{nombre}"], label=nombre)
    ax.set_title(f"Curvas de Kc FAO-56 – temporada {texto_principal} (fechas de Curicó)")
    ax.set_ylabel("Kc")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_curvas_kc.png", dpi=150)
    plt.close(fig)

    # Gráfico 2: ETc mensual por cultivo (temporada más reciente)
    mensual = principal[[f"etc_{n}" for n in nombres]].resample("MS").sum()
    mensual.columns = nombres
    mensual.index = mensual.index.strftime("%b %Y")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    mensual.plot(kind="bar", ax=ax, width=0.8)
    ax.set_title(f"ETc mensual por cultivo – {ESTACION}, temporada {texto_principal}")
    ax.set_ylabel("mm/mes")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=45)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_mensual_por_cultivo.png", dpi=150)
    plt.close(fig)

    # Gráfico 3: ETc de cada cultivo en cada temporada
    por_temporada = resumen.pivot(index="cultivo", columns="temporada", values="etc_mm")
    por_temporada = por_temporada.loc[nombres]
    fig, ax = plt.subplots(figsize=(10, 4.5))
    por_temporada.plot(kind="bar", ax=ax, width=0.75)
    ax.set_title(f"ETc de la temporada por cultivo – {ESTACION}")
    ax.set_ylabel("mm/temporada")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=0)
    ax.legend(title="Temporada")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "etc_temporada_por_cultivo.png", dpi=150)
    plt.close(fig)


def main():
    cultivos = pd.read_csv(ARCHIVO_KC)
    tabla = calcular_kc_y_etc(cargar_et0(), cultivos)
    resumen = resumen_temporadas(tabla, cultivos)

    print("ETc por cultivo y temporada (mm), con ET0 de la estación INIA:\n")
    print(resumen.pivot(index="cultivo", columns="temporada", values="etc_mm")
          .loc[list(cultivos["cultivo"])].to_string())
    print("\nLluvia durante la temporada activa de cada cultivo (mm):\n")
    print(resumen.pivot(index="cultivo", columns="temporada", values="lluvia_en_temporada_mm")
          .loc[list(cultivos["cultivo"])].to_string())

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    tabla.to_csv(CARPETA_RESULTADOS / "etc_diaria.csv", index_label="fecha")
    resumen.to_csv(CARPETA_RESULTADOS / "etc_resumen_temporadas.csv", index=False)
    graficar(tabla, cultivos, resumen)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
