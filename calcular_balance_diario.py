"""
Etapa 6: calendario de riego con balance hídrico diario del suelo.

La etapa 3 calcula el riego mes a mes y no guarda agua en el suelo de un mes a otro.
Esta etapa simula el suelo día a día (FAO-56, capítulo 8): el agua que dejan las
lluvias de invierno queda disponible en primavera, y cada riego repone lo que el
cultivo consumió desde el riego anterior. El resultado es un calendario: qué día
regar, cuántos mm y cuántas horas.

Datos de entrada:
  - resultados/etc_diaria.csv (etapa 2): ET0, lluvia, Kc y ETc diarios por temporada.
  - suelos_fao56.csv: agua retenida por tipo de suelo (FAO-56, Tabla 19).
  - suelo_raiz.csv: profundidad de raíces y fracción de agotamiento (FAO-56, Tabla 22),
    fracción de suelo mojado por el goteo y umbral de riego (fracción del RAW).
  - riego_goteo.csv (etapa 3): eficiencia e intensidad del sistema de goteo.
  - config.py: tipo de suelo por defecto.

Ejecutar con:  python3 calcular_balance_diario.py   (después de calcular_etc.py)
"""

import matplotlib.pyplot as plt
import pandas as pd

from balance_suelo import (agua_total_disponible, intervalo_maximo_por_mes,
                           resumen_simulacion, simular_temporada)
from calcular_riego import intensidad_aplicacion
from config import (CARPETA_RESULTADOS, ESTACION, SUELO_POR_DEFECTO, TEMPORADA_PRINCIPAL,
                    nombre_temporada)

ARCHIVO_ETC = CARPETA_RESULTADOS / "etc_diaria.csv"
ARCHIVO_RIEGO_MENSUAL = CARPETA_RESULTADOS / "riego_resumen_temporadas.csv"
CULTIVO_GRAFICO = "Cerezo"     # cultivo que se muestra en el gráfico diario


def preparar_cultivo(etc_diaria, cultivo):
    """Tabla diaria de un cultivo con las columnas que pide la simulación."""
    return pd.DataFrame({
        "et0_mm": etc_diaria["et0_estacion"],
        "lluvia_mm": etc_diaria["lluvia_mm"],
        "kc": etc_diaria[f"kc_{cultivo}"],
        "etc_mm": etc_diaria[f"etc_{cultivo}"],
    })


def simular_todo(etc_diaria, suelo, raices, sistemas):
    """Simula cada cultivo en cada temporada. Devuelve resumen y simulaciones diarias."""
    filas, simulaciones = [], {}
    for anio, datos in etc_diaria.groupby("temporada"):
        for cultivo in raices.index:
            raiz = raices.loc[cultivo]
            sistema = sistemas.loc[cultivo]
            taw = agua_total_disponible(suelo["theta_cc"], suelo["theta_pmp"],
                                        raiz["zr_m"], raiz["fraccion_mojada"])
            sim = simular_temporada(
                preparar_cultivo(datos, cultivo), taw, raiz["p"],
                raiz["umbral_raw"], sistema["eficiencia"],
                intensidad_aplicacion(sistema),
            )
            simulaciones[(anio, cultivo)] = sim
            resumen = resumen_simulacion(sim)
            filas.append({
                "temporada": nombre_temporada(anio),
                "cultivo": cultivo,
                "taw_mm": round(taw, 1),
                "umbral_raw": raiz["umbral_raw"],
                **resumen,
            })
    return pd.DataFrame(filas), simulaciones


def comparar_con_metodo_mensual(resumen):
    """Agrega el volumen de la etapa 3 (mensual, sin agua en el suelo) para comparar."""
    if not ARCHIVO_RIEGO_MENSUAL.exists():
        return resumen
    mensual = pd.read_csv(ARCHIVO_RIEGO_MENSUAL)[["temporada", "cultivo", "volumen_m3_ha"]]
    mensual = mensual.rename(columns={"volumen_m3_ha": "volumen_mensual_m3_ha"})
    comparado = resumen.merge(mensual, on=["temporada", "cultivo"], how="left")
    comparado["diferencia_%"] = (
        (comparado["volumen_m3_ha"] - comparado["volumen_mensual_m3_ha"])
        / comparado["volumen_mensual_m3_ha"] * 100
    ).round(1)
    return comparado


def graficar_balance(sim, cultivo, anio, suelo_nombre):
    """El gráfico clásico de balance: agotamiento del suelo, umbral RAW y riegos."""
    temporada = sim[sim["activo"]]
    desde = temporada.index.min() - pd.Timedelta(days=60)   # incluye el final del invierno
    datos = sim.loc[desde:temporada.index.max()]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 1.3]})
    ax1.plot(datos.index, datos["agotamiento_mm"], color="#8B5A2B",
             label="Agotamiento del suelo (Dr)")
    ax1.plot(datos.index, datos["raw_mm"], color="#D9822B", linestyle="--",
             label="Límite sin estrés (RAW)")
    ax1.plot(datos.index, datos["taw_mm"], color="gray", linestyle=":",
             label="Agua total disponible (TAW)")
    ax1.invert_yaxis()   # convención: más abajo = suelo más seco
    ax1.set_ylabel("mm faltantes para\ncapacidad de campo")
    ax1.set_title(f"Balance hídrico diario – {cultivo}, temporada {nombre_temporada(anio)}, "
                  f"suelo {suelo_nombre.lower()}")
    ax1.legend(loc="lower left")
    ax1.grid(alpha=0.3)

    ax2.bar(datos.index, datos["riego_neto_mm"], color="#3A6B35", label="Riego neto")
    ax2.bar(datos.index, datos["lluvia_efectiva_mm"], color="#7FB3D5", alpha=0.8,
            label="Lluvia efectiva")
    ax2.set_ylabel("mm/día")
    ax2.legend(loc="upper right")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "diario_balance_suelo.png", dpi=150)
    plt.close(fig)


def graficar_comparacion(comparado):
    """Riego de la temporada más reciente: método mensual (etapa 3) vs balance diario."""
    if "volumen_mensual_m3_ha" not in comparado:
        return
    principal = comparado[comparado["temporada"] == nombre_temporada(TEMPORADA_PRINCIPAL)]
    posiciones = range(len(principal))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.bar([p - 0.2 for p in posiciones], principal["volumen_mensual_m3_ha"], width=0.4,
           color="#C9B458", label="Mensual, sin agua en el suelo (etapa 3)")
    ax.bar([p + 0.2 for p in posiciones], principal["volumen_m3_ha"], width=0.4,
           color="#3A6B35", label="Balance diario del suelo (etapa 6)")
    ax.set_xticks(list(posiciones))
    ax.set_xticklabels(principal["cultivo"])
    ax.set_ylabel("m³/ha")
    ax.set_title(f"Riego bruto de la temporada {nombre_temporada(TEMPORADA_PRINCIPAL)}: "
                 "dos métodos")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CARPETA_RESULTADOS / "diario_vs_mensual.png", dpi=150)
    plt.close(fig)


def main():
    etc_diaria = pd.read_csv(ARCHIVO_ETC, parse_dates=["fecha"]).set_index("fecha")
    suelos = pd.read_csv("suelos_fao56.csv").set_index("suelo")
    raices = pd.read_csv("suelo_raiz.csv").set_index("cultivo")
    sistemas = pd.read_csv("riego_goteo.csv").set_index("cultivo")
    suelo = suelos.loc[SUELO_POR_DEFECTO]

    resumen, simulaciones = simular_todo(etc_diaria, suelo, raices, sistemas)
    comparado = comparar_con_metodo_mensual(resumen)
    comparado["primer_riego"] = pd.to_datetime(comparado["primer_riego"]).dt.strftime("%d-%m-%Y")

    print(f"Balance hídrico diario – {ESTACION}, suelo {SUELO_POR_DEFECTO.lower()} "
          f"(CC {suelo['theta_cc']}, PMP {suelo['theta_pmp']})\n")
    columnas = ["cultivo", "riegos", "primer_riego", "dias_entre_riegos_min", "volumen_m3_ha",
                "dias_con_estres", "horas_max_por_riego"]
    if "volumen_mensual_m3_ha" in comparado:
        columnas += ["volumen_mensual_m3_ha", "diferencia_%"]
    for temporada, datos in comparado.groupby("temporada"):
        print(f"Temporada {temporada}:")
        print(datos[columnas].to_string(index=False))
        print()

    sim_principal = simulaciones[(TEMPORADA_PRINCIPAL, CULTIVO_GRAFICO)]
    print(f"Intervalo máximo entre riegos sin estrés – {CULTIVO_GRAFICO} "
          f"{nombre_temporada(TEMPORADA_PRINCIPAL)} (días):")
    intervalos = intervalo_maximo_por_mes(sim_principal)
    print(intervalos.rename(lambda f: f.strftime("%b %Y")).to_string())

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    comparado.to_csv(CARPETA_RESULTADOS / "diario_resumen_temporadas.csv", index=False)
    calendario = sim_principal[sim_principal["riego_neto_mm"] > 0][
        ["etc_mm", "riego_neto_mm", "riego_bruto_mm", "horas_riego"]]
    calendario.to_csv(CARPETA_RESULTADOS /
                      f"diario_calendario_{CULTIVO_GRAFICO.lower()}_"
                      f"{nombre_temporada(TEMPORADA_PRINCIPAL)}.csv", index_label="fecha")
    graficar_balance(sim_principal, CULTIVO_GRAFICO, TEMPORADA_PRINCIPAL, SUELO_POR_DEFECTO)
    graficar_comparacion(comparado)
    print(f"\nResultados guardados en la carpeta '{CARPETA_RESULTADOS}/'")


if __name__ == "__main__":
    main()
