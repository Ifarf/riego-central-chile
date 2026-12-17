"""
Etapa 8: el mismo huerto en ocho estaciones INIA de O'Higgins y el Maule.

Las etapas 1 a 7 usan la estación San Jorge Los Niches (Curicó). Esta etapa repite
el cálculo en ocho estaciones, de norte a sur, para ver cuánto cambia la demanda
de agua dentro de la zona central:

  O'Higgins: Rayentué (Rengo) · Liceo Juan Buchanan (Peumo) · El Tambo (San Vicente) ·
             Peor es Nada (Chimbarongo)
  Maule:     San Jorge Los Niches (Curicó) · San Clemente · Santa Amada (Linares) ·
             Miraflores (Longaví)

Para cada estación y temporada:
  1. ET0 FAO-56 calculada con el clima de la estación y comparada con la ET0 de INIA.
  2. Riego del cerezo con el método mensual (etapa 3) y con el balance diario del
     suelo (etapa 6, suelo franco).

Las coordenadas y altitudes están en estaciones.csv (fichas de la Dirección
Meteorológica de Chile). Los archivos de cada estación están en datos_inia/.

Ejecutar con:  python3 comparar_estaciones.py
"""

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

from balance_suelo import agua_total_disponible, resumen_simulacion, simular_temporada
from calcular_et0_inia import calcular_et0, cargar_datos
from calcular_riego import intensidad_aplicacion, programa_mensual
from config import (CARPETA_RESULTADOS, SUELO_POR_DEFECTO, TEMPORADA_PRINCIPAL,
                    cargar_estaciones, nombre_temporada)
from kc_fao56 import curva_kc

CULTIVO = "Cerezo"


def datos_estacion(id_estacion, estacion):
    """Clima diario de una estación con la ET0 FAO-56 calculada."""
    diario = cargar_datos(id_estacion)
    return calcular_et0(diario, latitud=estacion["latitud"], altitud_m=estacion["altitud_m"])


def validacion(diario):
    """Mi ET0 vs la ET0 publicada por INIA, en los días con dato de ambas."""
    comun = diario.dropna(subset=["et0_inia"])
    dif = comun["et0_calculada"] - comun["et0_inia"]
    return {
        "dias_validacion": len(comun),
        "r_con_inia": round(comun["et0_calculada"].corr(comun["et0_inia"]), 3),
        "sesgo_mm_dia": round(dif.mean(), 2),
        "error_abs_mm_dia": round(dif.abs().mean(), 2),
    }


def riego_cerezo(datos, anio, cultivo, sistema, suelo, raiz):
    """Riego bruto del cerezo en una temporada con los dos métodos (m³/ha)."""
    tabla = datos[["lluvia_mm"]].copy()
    tabla[f"kc_{CULTIVO}"] = curva_kc(tabla.index, cultivo, anio)
    tabla[f"etc_{CULTIVO}"] = tabla[f"kc_{CULTIVO}"] * datos["et0_calculada"]
    mensual = programa_mensual(tabla, sistema)

    taw = agua_total_disponible(suelo["theta_cc"], suelo["theta_pmp"],
                                raiz["zr_m"], raiz["fraccion_mojada"])
    entrada = pd.DataFrame({
        "et0_mm": datos["et0_calculada"],
        "lluvia_mm": datos["lluvia_mm"],
        "kc": tabla[f"kc_{CULTIVO}"],
        "etc_mm": tabla[f"etc_{CULTIVO}"],
    })
    sim = simular_temporada(entrada, taw, raiz["p"], raiz["umbral_raw"],
                            sistema["eficiencia"], intensidad_aplicacion(sistema))
    diario = resumen_simulacion(sim)
    return {
        "etc_cerezo_mm": round(tabla[f"etc_{CULTIVO}"].sum()),
        "riego_mensual_m3_ha": round(mensual["volumen_m3_ha"].sum()),
        "riego_diario_m3_ha": round(diario["volumen_m3_ha"]),
        "riegos_balance_diario": diario["riegos"],
    }


def graficar(resumen, estaciones):
    """ET0 y riego del cerezo por estación en la temporada más reciente."""
    principal = resumen[resumen["temporada"] == nombre_temporada(TEMPORADA_PRINCIPAL)]
    region = principal["estacion"].map(estaciones.set_index("nombre")["region"])
    colores = {"O'Higgins": "#C0623A", "Maule": "#3A6B35"}
    y = list(range(len(principal)))[::-1]          # norte arriba
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    ax1.barh(y, principal["et0_mm"], color=region.map(colores))
    ax1.set_title("ET0 de la temporada (mm)")
    ax2.barh(y, principal["riego_diario_m3_ha"], color=region.map(colores))
    ax2.set_title("Riego del cerezo, balance diario (m³/ha)")
    ax1.set_yticks(y)
    ax1.set_yticklabels(principal["estacion"])
    for ax in (ax1, ax2):
        ax.grid(axis="x", alpha=0.3)
    fig.legend(handles=[Patch(color=c, label=r) for r, c in colores.items()],
               loc="lower center", ncol=2, frameon=False)
    fig.suptitle(f"Estaciones INIA de O'Higgins y el Maule, de norte a sur – temporada "
                 f"{nombre_temporada(TEMPORADA_PRINCIPAL)}")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(CARPETA_RESULTADOS / "estaciones_comparacion.png", dpi=150)
    plt.close(fig)


def main():
    estaciones = cargar_estaciones()
    cultivo = pd.read_csv("kc_cultivos.csv").set_index("cultivo", drop=False).loc[CULTIVO]
    sistema = pd.read_csv("riego_goteo.csv").set_index("cultivo", drop=False).loc[CULTIVO]
    suelo = pd.read_csv("suelos_fao56.csv").set_index("suelo").loc[SUELO_POR_DEFECTO]
    raiz = pd.read_csv("suelo_raiz.csv").set_index("cultivo").loc[CULTIVO]

    filas, validaciones = [], []
    for id_estacion, estacion in estaciones.iterrows():
        diario = datos_estacion(id_estacion, estacion)
        validaciones.append({"estacion": estacion["nombre"], **validacion(diario)})
        for anio, datos in diario.groupby("temporada"):
            filas.append({
                "estacion": estacion["nombre"],
                "temporada": nombre_temporada(anio),
                "et0_mm": round(datos["et0_calculada"].sum()),
                "lluvia_mm": round(datos["lluvia_mm"].sum()),
                "viento_m_s": round(datos["viento_2m"].mean(), 2),
                **riego_cerezo(datos, anio, cultivo, sistema, suelo, raiz),
            })

    resumen = pd.DataFrame(filas)
    validacion_tabla = pd.DataFrame(validaciones)

    print("Validación de la ET0 calculada contra la ET0 de INIA (todas las temporadas):")
    print(validacion_tabla.to_string(index=False))
    for temporada, datos in resumen.groupby("temporada"):
        print(f"\nTemporada {temporada} – cerezo, suelo {SUELO_POR_DEFECTO.lower()}:")
        print(datos.drop(columns="temporada").to_string(index=False))

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    resumen.to_csv(CARPETA_RESULTADOS / "estaciones_resumen.csv", index=False)
    validacion_tabla.to_csv(CARPETA_RESULTADOS / "estaciones_validacion_et0.csv", index=False)
    graficar(resumen, estaciones)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
